#!/usr/bin/env python3
"""Decode an RGD probe capture (tools/amap/probe.sh) into a readable timeline and a verdict.

    python3 tools/amap/decode.py rgd-capture.log [--raw] [--max N]

The capture lines come from src/rghook.c: T<ms> EVENT <id> <len> <hex>. INRG is the TLV payload of an incoming 0x52xx,
OUTRG is our 0x5200 control message (40 40 len id + TLVs), IDORIG/IDPATCH is the outgoing 0x1D01 before/after the patch,
NOTE SRC is the summary line per 0x5201. MARK lines come from probe.sh.
"""
import collections
import struct
import sys

RG_UPDATE = {
    1: ('route_state', 'n'), 2: ('maneuver_state', 'n'), 3: ('current_road', 's'), 4: ('destination', 's'),
    5: ('eta', 'n'), 6: ('tz', 'n'), 7: ('distance_remaining', 'n'), 8: ('distance_remaining_s', 's'),
    9: ('distance_remaining_units', 'n'), 10: ('distance_to_maneuver', 'n'), 11: ('distance_to_maneuver_s', 's'),
    12: ('distance_to_maneuver_units', 'n'), 13: ('maneuver_list', 'h'), 14: ('maneuver_count', 'n'),
    15: ('being_shown', 'n'), 16: ('lane_index', 'n'), 17: ('lane_total', 'n'), 18: ('lane_showing', 'n'),
    19: ('source', 's'), 20: ('supports_rgd', 'n'),
}
RG_MANEUVER = {
    0: ('component', 'n'), 1: ('index', 'n'), 2: ('description', 's'), 3: ('type', 'n'), 4: ('after_road', 's'),
    5: ('distance', 'n'), 6: ('distance_s', 's'), 7: ('distance_units', 'n'), 8: ('driving_side', 'n'),
    9: ('junction_type', 'n'), 10: ('junction_angles', 'h'), 11: ('exit_angle', 'i'), 12: ('linked_lanes', 'n'),
    13: ('exit_info', 's'),
}
RG_LANES = {0: ('component', 'n'), 1: ('index', 'n'), 2: ('lane_group', 'x'), 3: ('text', 's')}
ID_PARAMS = {6: ('messages_sent_by_accessory', 'h'), 7: ('messages_received_from_device', 'h'),
             30: ('route_guidance_display_component', 'x')}
COMPONENT = {0: ('component_id', 'n'), 1: ('name', 's'), 2: ('max_cur_road', 'n'), 3: ('max_dest', 'n'),
             4: ('max_after_road', 'n'), 5: ('max_maneuver_desc', 'n'), 6: ('max_maneuvers', 'n'),
             7: ('max_lane_desc', 'n'), 8: ('max_lanes', 'n')}


def tlvs(buf):
    i = 0
    while i + 4 <= len(buf):
        ln, pid = struct.unpack('>HH', buf[i:i + 4])
        if ln < 4 or i + ln > len(buf):
            break
        yield pid, buf[i + 4:i + ln]
        i += ln


def value(kind, raw):
    if kind == 's':
        return raw.split(b'\0')[0].decode('utf-8', 'replace')
    if kind == 'h':
        return [struct.unpack('>H', raw[j:j + 2])[0] for j in range(0, len(raw) - 1, 2)]
    if kind == 'n':
        return int.from_bytes(raw, 'big')
    if kind == 'i':
        return int.from_bytes(raw, 'big', signed=True)
    return raw.hex()


def decode(buf, table):
    out = []
    for pid, raw in tlvs(buf):
        name, kind = table.get(pid, (str(pid), 'x'))
        out.append((name, value(kind, raw) if kind != 'x' else raw.hex()))
    return out


def component_text(raw):
    return '; '.join(f'{n}={v}' for n, v in decode(raw, COMPONENT))


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 1
    raw_wanted = '--raw' in argv
    limit = 0
    if '--max' in argv:
        limit = int(argv[argv.index('--max') + 1])
    lines = open(argv[1], 'r', errors='replace').read().splitlines()

    counts = collections.Counter()
    declarations = []
    marks = []
    packets = []
    events = []
    trend = collections.OrderedDict()

    for line in lines:
        parts = line.split()
        if len(parts) >= 3 and parts[1] == 'MARK':
            marks.append((parts[0], ' '.join(parts[2:])))
            continue
        if len(parts) < 4 or not parts[0].startswith('T'):
            continue
        t, ev, mid = parts[0][1:], parts[1], parts[2].lower()
        if ev == 'NOTE':
            rest = ' '.join(parts[2:])
            if rest.startswith('SRC '):
                toks = rest.split()
                name = toks[1].strip('"')
                trend[name] = (t, dict(x.split('=', 1) for x in toks if '=' in x))
            continue
        try:
            length = int(parts[3])
            data = bytes.fromhex(parts[4]) if len(parts) > 4 else b''
        except (ValueError, IndexError):
            continue
        if len(data) != length:
            data = bytes.fromhex(''.join(parts[4:]))
        counts[ev] += 1
        if ev == 'INRG':
            packets.append((t, mid, data))
            if limit and len(packets) > limit:
                packets.pop(0)
            continue
        if ev == 'IDPATCH':
            for pid, raw in tlvs(data[6:]):
                if pid == 30:
                    declarations.append(component_text(raw))
            continue
        if ev == 'OUTRG' and raw_wanted:
            events.append(f'{t}ms OUTRG 0x{mid} ' + str(decode(data[6:], {
                0: ('component', 'n'), 1: ('request_source', 'n'), 2: ('request_supports', 'n'),
                3: ('request_exit_info', 'n')})))

    print(f'lines: {len(lines)}, INRG: {counts["INRG"]}, IDPATCH: {counts["IDPATCH"]}, '
          f'OUTRG: {counts["OUTRG"]}, sources: {len(trend)}')
    if marks:
        print('\nmarks:')
        for t, m in marks:
            print(f'  {t}  {m}')

    print('\nsources:')
    for name, (t, m) in trend.items():
        print(f'  {name:12s} supports={m.get("supports", "?"):>2s} maneuvers={m.get("maneuvers", "?"):>3s} '
              f'lanes={m.get("lanes", "?"):>3s} listed={m.get("listed", "?"):>2s} '
              f'state={m.get("state", "?")}  (last at {t}ms)')

    if declarations:
        print('\ndeclaration in the real 0x1D01 (last):')
        print('  ' + declarations[-1])

    if raw_wanted:
        print('\nour 0x5200 requests:')
        for e in events:
            print('  ' + e)
        print('\nraw packets:')
        for t, mid, data in packets:
            table = RG_UPDATE if mid == '5201' else RG_MANEUVER if mid == '5202' else RG_LANES
            print(f'  {t}ms 0x{mid}  ' + '; '.join(f'{n}={v}' for n, v in decode(data, table)))

    print('\nverdict:')
    has_m = any(int(m.get('maneuvers', 0)) > 0 or int(m.get('listed', 0)) > 0 for _, m in trend.values())
    sup = {m.get('supports') for _, m in trend.values()}
    if has_m:
        print('  SUCCESS: the app sent maneuvers; the data path works')
    elif not trend:
        print('  NO DATA: no 0x5201 at all - open the app and start a route from the car screen')
    elif sup == {'0'}:
        print('  APP-SIDE: every 0x5201 says SourceSupportsRGD=0 and no maneuvers followed')
        print('  next: exp 2 / 4 / 64 (reconnect), then exp 1; compare declarations above')
    else:
        print('  link alive, no maneuvers: inspect the raw packets above')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
