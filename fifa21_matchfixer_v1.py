#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FIFA 21 Match Fixer v1.0 - standalone tool.

Sets the exact score of career-mode matches before you sim them:
attach to the game, load the fixture list, pick a match, type the
score, done. The Calendar screen is NOT needed.

Fixes are queued by home/away team pair and each is applied once. The
queue is mirrored to matchfixer_queue.json next to the tool, so it
survives closing the tool, and the loaded fixture list is cached per
career in matchfixer_fixtures.json, so Load fixtures works without
simming a day first.
"""

import array
import collections
import re
import struct
import sys
import threading
import time

# ---------------------------------------------------------------------------
# Code cave 1: match fixing (pre-assembled, position independent).
# Layout: [code][ret qword][count dword][16 x 16-byte entries][diag][ring]
# Entry: home_id, away_id, home_goals, away_goals (uint32 each).
#   0xFFFFFFFF as an id = wildcard (matches any team).
# Diag header (32 bytes): magic, calls, matches, widx, last_struct qword,
#   slot_ptr qword. Ring: 64 x 32-byte slots
#   (seq, flags, home, away, pre_dword, post_dword, hg, ag);
#   flags bit0 = score applied, bit1 = queue was nonempty,
#   bit2 = rejected: bad record pointer (no game memory touched),
#   bit3 = score write blocked (bad target pointer; fix kept queued),
#   bit4 = rejected: implausible team ids (not a simulated match).
# Only runtime patch: qword at CAVE_RET_OFF = address of hook site + 6.
# v1.5: the queue-scan loop used to step entry+0x14, entry+0x24, ...
# (the +4 ran again on every iteration), so only queue entry 0 could
# ever match and every later queued fix was silently skipped. The
# loop-back jump now skips the +4, so entries step by 0x10 as intended.
# ---------------------------------------------------------------------------
CAVE_BLOB = bytes.fromhex("488b0b4157415441554152565352504889c24c8bac24f80000004531c94531e44531ff4d85ed744d4981fd00000100724448b8ffffffffff7f00004939c5773549f7c503000000752c458ba534010000458bbd380100004585e4741f4585ff741a4181fcffffff0077114181ffffffff007708eb0a4183c904eb044183c9104c8d15ce02000041ff42044d896a10418b720cc1e605498d74322049897218418b5a04891e31db833da3010000000f95c3d1e34409cb895e044489660844897e0c41f7c1140000007516418b9d30010000895e10418b9d3c010000895e14eb0ec7461000000000c7461400000000c74618ffffffffc7461cffffffff418b5a0cffc383e33f41895a0c41f7c1140000000f851901000031f64c8d153201000041833a000f84060100004983c20441833aff7405453922750f41837a04ff742145397a047502eb19ffc64c8d2d01010000413b75000f8dd50000004983c210ebcd418b4208458b6a0c49c1e5204c09e84885d20f84a20000004881fa000001000f829500000049bdffffffffff7f00004c39ea0f878200000048f7c20300000075794c8d15ad01000041ff42084d8b6a184d85ed7414418945184889c348c1eb2041895d1c41834d0401488902488d1d7e000000448b2b41ffcd44892b4439ee744e48c1e604488d5c330449c1e504488d355c0000004a8d742e04448b2e44892b448b6e0444896b04448b6e0844896b08448b6e0c44896b0ceb154c8d15340100004d8b6a184d85ed740541834d0408585a5b5e415a415d415c415f488b00ff25000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000001000a6d1000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000")
CAVE_RET_OFF = 579
CAVE_ARR_OFF = 592
CAVE_DIAG_OFF = 852
CAVE_SIZE = 2932
RING_SLOTS = 64
RING_ENT = 32
DIAG_MAGIC = 0xD1A60010
MAX_ENTRIES = 16     # code-cave queue capacity (fixed by the hook blob)
ENTRY_SIZE = 16
MAX_FIXES = 100      # user-facing queue cap; the cave holds the first 16
                     # and the tool refills it as the game consumes fixes
WILDCARD = 0xFFFFFFFF

# ---------------------------------------------------------------------------
# Code cave 2: calendar capture (port of the CT "ScheduleEditor" script).
# Hook site AOB: 41 8B C5 89 85 90 00 00 00 (9 bytes).
# Layout: [code][ret qword][basePtr qword][count dword][indices]
# NOTE: the CT stores only r14d (low 32 bits of basePtr) and relies on
# freshly allocated zeroed memory for the high half, which silently breaks
# when the calendar struct sits above 4 GB. We store the full 64-bit r14.
# Only runtime patch: qword at CAL_RET_OFF = address of hook site + 9.
# ---------------------------------------------------------------------------
CAL_BLOB = bytes.fromhex("8b45e041525241514150505641564531d24531c989c24c8d058b0000004d89304189580885db745d81fb88010000774d85d2744981fa000001007241488b024885c07439483d00000100723148beffffffffff7f00004839f077224983c00c428b34884389349049ffc149ffc24181fa880100007d0f4939d975e4eb084181480800000080e94a0600005841595a415a4489e8898590000000ff25000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000415e5e58415848ff050b000000e9a5f9ffff0000000000000000000000000000")
CAL_RET_OFF = 159
CAL_DATA_OFF = 168
CAL_SIZE = 1780
CAL_ISLAND_OFF = 1748   # trampoline island (18 bytes) in the tail
CAL_SER_OFF = 1772      # calendar fire serial qword (hook v1.8+)
CAL_MAX = 392   # tail 32 bytes hold the v1.8 serial + island
CAL_HOOK_LEN = 9
# older blob layouts, so Attach can still clean up hooks an older run
# left in a running game (their ret qword sits at a different offset)
LEGACY_RET_OFF = {"matchfix": [420], "calendar": [104]}

# ---------------------------------------------------------------------------
# The match hook learns the real fixture records, all on the Python
# side. Every simulated match passes through the match-fix hook with
# r13 = the game's match record (the hook reads the home id at
# [r13+0x134] and the away id at [r13+0x138], and the cave diagnostics
# already store r13). The tool copies a memory window around that record
# on every hook call, learns which offset holds the match date, and uses
# the record shape - two different real team ids at +0x134/+0x138 and a
# valid date at the learned offset - to find the whole fixture list in
# memory. This replaces guessing which dated 0x28-byte record run is the
# schedule; the team fields are the exact ones the game itself passes
# to the hook.
CAP_BACK = 0x200          # capture window: bytes read before r13
CAP_FWD = 0x600           # ... and after it
MAX_CAPTURES = 12         # distinct match records kept for learning
_CAPTURES = []            # validated capture dicts (see _capture_from_diag)
# The calendar hook overwrites its cave on EVERY call, and many calls
# carry an empty schedule (the Calendar screen fires it constantly), so
# a good capture can be wiped a second after the game made it. The poll
# loop snapshots every valid capture into _CAL_SNAP; Load fixtures uses
# the newest snapshot when the live cave is empty.
_CAL_SNAP = {"base": 0, "count": 0, "indices": (), "at": None,
             "logs": 0}
TMPL_SCAN_TIMEOUT = 120.0 # seconds; the template memory scan's time limit
LAYOUT_FORMAT = 1         # matchfixer_layout.json format version
_EXE = {"base": 0, "size": 0}   # game exe module (for rva markers)

GAME_PROC = "FIFA21.exe"
GAME_MODULE = "FootballCompEng_Win64_retail.dll"
AOB_PATTERN = bytes.fromhex("48 8B 0B 48 8B 00")  # mov rcx,[rbx] ; mov rax,[rax]
HOOK_LEN = 6  # bytes overwritten at the hook site (jmp rel32 + nop)
CAL_AOB = bytes.fromhex("41 8B C5 89 85 90 00 00 00")
# DatabaseBasePtr AOB (in FIFA21.exe): cmove r14,[rip+disp32] ; mov ecx,[r14+8]
DBBASE_AOB = "4C 0F 44 35 ?? ?? ?? ?? 41 8B 4E 08"

# teams db table layout (from the CT consts.lua)
TEAMID_OFF = 0x80
TEAMID_STARTBIT = 4
TEAMID_DEPTH = 18
TEAMNAME_OFF = 0x1A
TEAMNAME_MAX = 60
TBL_FIRST_RECORD = 0x30
TBL_RECORD_SIZE = 0x44
TBL_WRITTEN = 0x7C

# fixture / standings record layout (from the CT schedule editor form)
FIX_REC_SIZE = 0x28
SANITY_MAX_TEAMS = 400      # sanity limit (tuned); 150 wrongly rejected a
                            # modded 193-team career (many cup pools); the
                            # 762-team table is the real ceiling
SANITY_MAX_FIX = 1500       # sanity limit (tuned)
SANITY_MIN_RECIP = 0.30     # sanity limit (tuned)


def _recip_veto(n, recip, selfplay, opp_med, mapped_frac):
    """True when a low reverse-pairing rate means junk rather than a
    single round-robin league (each pairing is played once, so reverse
    fixtures are rare legitimately). Such a low rate rejects only when
    another junk sign agrees: self-plays, too few distinct opponents,
    or a poor standings mapping."""
    if n < 300 or recip >= SANITY_MIN_RECIP:
        return False
    return selfplay > 0 or opp_med < 4 or mapped_frac < 0.95
FIX_DATE_OFF = 0x14          # dword, decimal YYYYMMDD
FIX_HOMEIDX_OFF = 0x1A       # word, index into standings list
FIX_AWAYIDX_OFF = 0x1E       # word
STAND_REC_SIZE = 0x28
STAND_TEAMID_OFF = 0x14      # dword


def parse_aob_wild(pattern):
    """'4C 0F ?? 41' -> (bytes with 0 at wildcards, mask bytes 0/1)."""
    bs, mask = [], []
    for tok in pattern.split():
        if tok in ("??", "?"):
            bs.append(0)
            mask.append(0)
        else:
            bs.append(int(tok, 16))
            mask.append(1)
    return bytes(bs), bytes(mask)


def find_wild(haystack, bs, mask, start=0):
    """First index >= start where masked pattern matches, or -1."""
    n = len(bs)
    first = bytes([bs[0]]) if mask[0] else None
    i = start
    while True:
        if first is not None:
            i = haystack.find(first, i)
            if i < 0:
                return -1
        elif i + n > len(haystack):
            return -1
        if i + n > len(haystack):
            return -1
        ok = True
        for j in range(n):
            if mask[j] and haystack[i + j] != bs[j]:
                ok = False
                break
        if ok:
            return i
        i += 1


def find_orphan_jmps(data, base, hook_len):
    """Yield (hook_addr, cave_addr) for every `jmp rel32` + NOP padding
    in `data` (a buffer mapped at `base`) - the footprint our hook
    leaves at its site. Callers must verify the target before trusting
    a hit."""
    tail = hook_len - 5
    i = 0
    while True:
        i = data.find(b"\xe9", i)
        if i < 0 or i + hook_len > len(data):
            return
        if data[i + 5:i + hook_len] == b"\x90" * tail:
            rel = struct.unpack_from("<i", data, i + 1)[0]
            yield base + i, base + i + 5 + rel
        i += 1


def selftest():
    ok = True

    def check(name, cond):
        nonlocal ok
        print(("PASS" if cond else "FAIL"), name)
        ok = ok and cond

    # --- blob 1 (match fixing) ---
    check("mf blob size", len(CAVE_BLOB) == CAVE_SIZE)
    check("mf starts mov rcx,[rbx]", CAVE_BLOB[:3] == bytes.fromhex("48 8B 0B"))
    check("mf push r15/r12", CAVE_BLOB[3:7] == bytes.fromhex("41 57 41 54"))
    check("mf offsets",
          0 < CAVE_RET_OFF < CAVE_ARR_OFF < CAVE_DIAG_OFF < CAVE_SIZE)
    check("mf ret slot jmp [rip]", CAVE_BLOB[CAVE_RET_OFF - 6:CAVE_RET_OFF - 4] == b"\xff\x25")
    check("mf 16 entries",
          CAVE_DIAG_OFF - (CAVE_ARR_OFF + 4) == MAX_ENTRIES * ENTRY_SIZE)
    check("mf diag magic",
          struct.unpack_from("<I", CAVE_BLOB, CAVE_DIAG_OFF)[0] == DIAG_MAGIC)
    _z = bytearray(CAVE_BLOB[CAVE_RET_OFF:])
    _z[CAVE_DIAG_OFF - CAVE_RET_OFF:CAVE_DIAG_OFF - CAVE_RET_OFF + 4] = b"\0" * 4
    check("mf data zeroed", set(_z) == {0})
    check("mf ring fits",
          CAVE_SIZE - (CAVE_DIAG_OFF + 32) == RING_SLOTS * RING_ENT)
    check("mf reads struct stack slot",
          bytes.fromhex("4C8BAC24F8000000") in CAVE_BLOB)
    check("mf reads home/away ids",
          bytes.fromhex("458BA534010000") in CAVE_BLOB
          and bytes.fromhex("458BBD38010000") in CAVE_BLOB)

    # --- blob 2 (calendar capture) ---
    check("cal blob size", len(CAL_BLOB) == CAL_SIZE)
    check("cal starts mov eax,[rbp-20]", CAL_BLOB[:3] == bytes.fromhex("8B 45 E0"))
    check("cal offsets", 0 < CAL_RET_OFF < CAL_DATA_OFF < CAL_SIZE)
    check("cal ret slot jmp [rip]", CAL_BLOB[CAL_RET_OFF - 6:CAL_RET_OFF - 4] == b"\xff\x25")
    check("cal data zeroed", set(CAL_BLOB[CAL_RET_OFF:CAL_ISLAND_OFF])
          == {0} and set(CAL_BLOB[CAL_ISLAND_OFF + 18:]) == {0})
    check("cal index area", CAL_SIZE - (CAL_DATA_OFF + 12)
          == (CAL_MAX + 8) * 4)
    check("cal stores full r14", bytes.fromhex("4D 89 30") in CAL_BLOB)
    # --- v40: the fire-serial trampoline ---
    check("v40 cal index caps at 392",
          CAL_BLOB[0x2A] == 0x88 and CAL_BLOB[0x70] == 0x88)
    check("v40 cal exit redirects to the island",
          CAL_BLOB[0x85] == 0xE9)
    check("v40 cal island increments the serial",
          bytes(CAL_BLOB[0x6D4:0x6DA]).hex() == "415e5e584158"
          and bytes(CAL_BLOB[0x6DA:0x6E1]).hex() == "48ff050b000000")
    check("v40 serial sits past the indices",
          CAL_DATA_OFF + 12 + CAL_MAX * 4 <= CAL_ISLAND_OFF
          < CAL_SER_OFF <= CAL_SIZE - 8)
    check("v41 team cap raised for modded careers",
          SANITY_MAX_TEAMS == 400)
    # --- v42: reverse-pairing check vetoes junk only ---
    check("v42 single round-robin career accepted",
          not _recip_veto(401, 0.25, 0, 9, 0.99))
    check("v42 junk vetoed (few distinct opponents)",
          _recip_veto(400, 0.19, 0, 2, 0.99))
    check("v42 junk vetoed (self-plays)",
          _recip_veto(400, 0.19, 3, 9, 0.99))
    check("v42 junk vetoed (poor mapping)",
          _recip_veto(400, 0.19, 0, 9, 0.60))
    check("v42 small lists and healthy leagues untouched",
          not _recip_veto(200, 0.19, 0, 2, 0.5)
          and not _recip_veto(380, 0.90, 0, 18, 1.0))

    # --- wildcard matcher ---
    bs, mask = parse_aob_wild(DBBASE_AOB)
    buf = bytes.fromhex("90 90 4C 0F 44 35 AA BB CC DD 41 8B 4E 08 90")
    check("wild find", find_wild(buf, bs, mask) == 2)
    check("wild no false hit", find_wild(b"\x4c\x0f\x44\x35\x01\x02\x03\x04\x41\x8b\x4e\x09", bs, mask) == -1)

    # --- pure parsing logic on synthetic memory ---
    read, exe_base, exe_size, cal_data = _synthetic_world()
    names = read_team_names(read, exe_base, exe_size, lambda *a: None)
    fixtures = _read_fixtures_legacy(read, cal_data, lambda *a: None)
    check("teams parsed", names.get(241) == "FC Barcelona" and names.get(110839) == "SD Huesca")
    check("deleted record skipped", 999 not in names)
    check("fixtures parsed", fixtures == [(20301213, 241, 110839), (20301220, 110839, 241)])
    dstr = date_str(fixtures[0][0])
    check("date format", dstr == "13/12/2030")


    for mode in ("bfs", "scan", "runs"):
        sm, base, idx, nm, fixb, stb = _discovery_world(mode)
        r = discover_fixtures(sm.read, sm.regions(), base, idx, nm,
                              lambda *a: None)
        want_st = stb
        check("discovery %s" % mode,
              r is not None and r[0] == fixb and r[1] == want_st)
    # --- generic slot-table solve (no anchor teams, any league) ---
    import random as _r
    rnd = _r.Random(5)
    sm = _SegMem()
    sm.add(0x10000000, 0x400000)
    sm.add(0x20000000, 0x1000000)
    nm = {}
    for k in range(733):
        nm[1000 + k * 7] = "T%d" % k
    idlist = sorted(nm)
    STR = 0x34
    F0 = 0x20000000 + 0x1234 * 4
    base_slot = 3000
    league_slots = list(range(base_slot, base_slot + 20))
    league_ids = [idlist[n * 30 + 5] for n in range(20)]
    tab = {}
    for i in range(2800, 3300):
        tab[i] = rnd.choice(idlist) if rnd.random() < 0.8 \
            else rnd.randrange(1, 50)
    for n, sl in enumerate(league_slots):
        tab[sl] = league_ids[n]
    for i, v in tab.items():
        sm.put(F0 + i * STR, struct.pack("<I", ((v - 1) & 0x3FFFF) | 0x40000))
    recs = []
    def mk(d, hi, ai):
        raw = bytearray(FIX_REC_SIZE)
        raw[0x14:0x18] = struct.pack("<I", d)
        raw[0x1A:0x1C] = struct.pack("<H", hi)
        raw[0x1E:0x20] = struct.pack("<H", ai)
        return (d, bytes(raw))
    d = 20210109
    for i in range(20):
        h, a = league_slots[i], league_slots[(i * 7 + 3) % 20]
        if h == a:
            continue
        recs.append(mk(d, h, a))
        d += 7
        recs.append(mk(d, a, h))
        d += 7
    _SLOTNORM["mask"], _SLOTNORM["delta"] = 0xFFFFFFFF, 0
    anch = {league_slots[0]: league_ids[0], league_slots[7]: league_ids[7]}
    res = solve_standings(sm.read, sm.regions(), recs, nm, lambda *a: None,
                          anchors=anch)
    check("v24 generic slot table found, pinned by standings anchors",
          res is not None and res[1] == STR
          and _norm(_u32(sm.read(res[0] + league_slots[0] * STR, 4)))
          == league_ids[0]
          and _norm(_u32(sm.read(res[0] + league_slots[7] * STR, 4)))
          == league_ids[7])
    # without anchors a consistent table must still be found (identity
    # can be shifted inside one league block; structure alone can only
    # guarantee a clean bijection onto real teams)
    _SLOTNORM["mask"], _SLOTNORM["delta"] = 0xFFFFFFFF, 0
    res2 = solve_standings(sm.read, sm.regions(), recs, nm, lambda *a: None)
    ok2 = False
    if res2:
        mapped = [_norm(_u32(sm.read(res2[0] + s * res2[1], 4)))
                  for s in league_slots]
        ok2 = (len(set(mapped)) == len(mapped)
               and all(x in nm for x in mapped))
    check("v24 anchor-free slot table is a clean bijection", ok2)
    _SLOTNORM["mask"], _SLOTNORM["delta"] = 0xFFFFFFFF, 0
    # --- structural score of a mapped fixture list ---
    good_fix = [(20210101 + i, 100 + (i % 10), 200 + (i % 10))
                for i in range(10)]
    good_fix += [(20210201 + i, 200 + (i % 10), 100 + (i % 10))
                 for i in range(10)]
    sc_g, st_g = _structural_score(good_fix)
    bad_fix = [(20210101 + i, 100 + i, 100 + i) for i in range(10)]
    sc_b, st_b = _structural_score(bad_fix)
    check("v24 structure: reciprocal schedule beats self-play list",
          sc_g > sc_b and st_b["selfplay"] == 10
          and st_g["selfplay"] == 0 and st_g["recip"] == 1.0)
    # --- calibration rejects self-play field pairs ---
    nmc = {5000 + k: "Club%d" % k for k in range(30)}
    calrecs = []
    for i in range(5):
        for (hid, aid) in ((5000 + i, 5010 + i), (5010 + i, 5000 + i)):
            v = 0
            v |= hid << 8          # true home-id field (bias 0)
            v |= aid << 40         # true away-id field
            v |= hid << 80         # distractor pair: same id twice ->
            v |= hid << 104        # maps every match as a self-play
            raw = bytearray(v.to_bytes(FIX_REC_SIZE, "little"))
            struct.pack_into("<I", raw, FIX_DATE_OFF, 20210301 + i)
            calrecs.append((20210301 + i, bytes(raw)))
    cal = calibrate_team_fields(calrecs, nmc, lambda *a: None)
    check("v24 calibration picks the pair forming a real schedule",
          cal is not None and cal[2] == 0
          and sorted((cal[0], cal[1])) == [8, 40])
    # --- end to end: a junk dated-record run (960 records decoding to
    # nonsense teams) must not win over the real fixture list, and
    # nothing is hardcoded to a league ---
    _CACHE.clear()
    del _RUNS[:]
    sm7 = _SegMem()
    sm7.add(0x78000000, 0x400000)
    nm7 = {6000 + k: "Club%d" % k for k in range(20)}
    nm7.update({7000 + k: "Other%d" % k for k in range(30)})
    # junk run: 960 dated records, reciprocal small slot numbers, no
    # embedded team ids (like a sim-results array)
    jB7 = 0x78000000
    for i in range(960):
        raw = bytearray(FIX_REC_SIZE)
        struct.pack_into("<I", raw, FIX_DATE_OFF, 20201001 + (i % 28))
        struct.pack_into("<H", raw, FIX_HOMEIDX_OFF, 1 + (i % 20))
        struct.pack_into("<H", raw, FIX_AWAYIDX_OFF, 1 + ((19 - i) % 20))
        sm7.put(jB7 + i * FIX_REC_SIZE, bytes(raw))
    # real run: a full 20-club round robin, slots 100..119
    fB7 = 0x78100000
    sB7 = 0x78200000
    k = 0
    for x in range(20):
        for y in range(20):
            if x == y:
                continue
            raw = bytearray(FIX_REC_SIZE)
            struct.pack_into("<I", raw, FIX_DATE_OFF, 20201101 + (k % 28))
            struct.pack_into("<H", raw, FIX_HOMEIDX_OFF, 100 + x)
            struct.pack_into("<H", raw, FIX_AWAYIDX_OFF, 100 + y)
            sm7.put(fB7 + k * FIX_REC_SIZE, bytes(raw))
            k += 1
    nreal = k
    for s_ in range(100, 120):
        sm7.put(sB7 + s_ * STAND_REC_SIZE + STAND_TEAMID_OFF,
                struct.pack("<I", 6000 + s_ - 100))
    # a pointer to the real array with a standings container nearby, so
    # discovery step 3 finds the standings list
    cX7, pX7 = 0x78300000, 0x78310000
    sm7.put(cX7 + 0x30, struct.pack("<Q", sB7))
    sm7.put(pX7, struct.pack("<Q", fB7))
    sm7.put(pX7 + 8, struct.pack("<Q", cX7))
    logs7 = []
    fx7b = _read_fixtures_legacy(sm7.read, None, logs7.append,
                         regions=sm7.regions(), names=nm7)
    check("v24 junk run does not win; real round robin loaded",
          len(fx7b) == nreal
          and all(6000 <= h < 6020 and 6000 <= a < 6020
                  for _d, h, a in fx7b))
    check("v24 junk run visibly rejected in the log",
          any("could not be used" in l or "NOT used" in l or "structure"
              in l for l in logs7))
    # --- merge of several runs ---
    sm = _SegMem()
    sm.add(0x30000000, 0x100000)
    def put_run(base, dates_):
        for i, d in enumerate(dates_):
            raw = bytearray(FIX_REC_SIZE)
            raw[FIX_DATE_OFF:FIX_DATE_OFF + 4] = struct.pack("<I", d)
            raw[0x1A:0x1C] = struct.pack("<H", 100 + i)
            sm.put(base + i * FIX_REC_SIZE, bytes(raw))
    put_run(0x30000000, [20201001 + i for i in range(10)])
    put_run(0x30008000, [20201101 + i for i in range(9)])
    ds = set()
    for b in (0x30000000, 0x30008000):
        for i in range(10):
            ds.add(b + i * FIX_REC_SIZE + FIX_DATE_OFF)
    runs = _bases_by_runs(ds, 8)
    seen = set()
    r1 = _read_extra_runs(sm.read, runs, seen, lambda *a: None)
    r2 = _read_extra_runs(sm.read, runs, seen, lambda *a: None)
    check("v9 two runs found", len(runs) == 2)
    check("v9 runs merged, deduped", len(r1) >= 18 and len(r2) == 0)
    # --- robust discovery ---
    txt = bytearray(b"NAME=\"PRESS_CONF\" /> \r\n x" * 3)[:FIX_REC_SIZE]
    struct.pack_into("<I", txt, FIX_DATE_OFF, 20201104)
    check("v11 ASCII record rejected", not _rec_ok(bytes(txt)))
    good = bytearray(FIX_REC_SIZE)
    struct.pack_into("<I", good, FIX_DATE_OFF, 20201017)
    struct.pack_into("<H", good, 0x1A, 4038)
    struct.pack_into("<H", good, 0x1E, 4022)
    check("v11 real record accepted", _rec_ok(bytes(good)))
    sm = _SegMem()
    sm.add(0x50000000, 0x100000)
    for i in range(60):
        r = bytearray(FIX_REC_SIZE)
        struct.pack_into("<I", r, FIX_DATE_OFF, 20201001 + (i % 28))
        struct.pack_into("<H", r, 0x1A, 100 + i % 10)
        struct.pack_into("<H", r, 0x1E, 200 + i % 7)
        sm.put(0x50000000 + i * FIX_REC_SIZE, bytes(r))
        t = bytearray((b"=\"abc\"/>\r\n<X " * 4)[:FIX_REC_SIZE])
        struct.pack_into("<I", t, FIX_DATE_OFF, 20201001 + (i % 28))
        sm.put(0x50010000 + i * FIX_REC_SIZE, bytes(t))
    check("v11 real run quality > 0",
          _run_quality(sm.read, 0x50000000, 60) > 0)
    check("v11 text run quality == 0",
          _run_quality(sm.read, 0x50010000, 60) == 0)
    dd = _scan_dates(sm.read, sm.regions(), lambda *a: None)
    check("v11 fast date scan finds aligned dates",
          0x50000000 + FIX_DATE_OFF in dd)
    # junk indices must not break the structure walk
    sm2, base, idx, nm, fixb, stb = _discovery_world("bfs")
    _CACHE.clear()
    d = discover_fixtures(sm2.read, sm2.regions(), base,
                          idx + [749809480, 4000000000], nm, lambda *a: None)
    check("v11 junk indices tolerated", d is not None and d[0] == fixb)
    d2 = discover_fixtures(sm2.read, [], base, idx, nm, lambda *a: None)
    check("v11 cache reused", d2 is not None and d2[0] == fixb)
    _CACHE.clear()
    # --- Load fixtures with an empty calendar capture ---
    sm3 = _SegMem()
    sm3.add(0x60000000, 0x100000)
    cal0 = 0x60000000
    sm3.put(cal0, struct.pack("<QI", 0, 0))      # base_ptr = 0, count = 0
    fX, sX, cX, pX = 0x60010000, 0x60020000, 0x60030000, 0x60030400
    nm3 = {}
    for s in list(range(100, 110)) + list(range(200, 207)):
        nm3[1000 + s] = "Team%d" % s
        sm3.put(sX + s * STAND_REC_SIZE + STAND_TEAMID_OFF,
                struct.pack("<I", 1000 + s))
    for i in range(30):
        raw = bytearray(FIX_REC_SIZE)
        struct.pack_into("<I", raw, FIX_DATE_OFF, 20201001 + i)
        struct.pack_into("<H", raw, 0x1A, 100 + i % 10)
        struct.pack_into("<H", raw, 0x1E, 200 + i % 7)
        sm3.put(fX + i * FIX_REC_SIZE, bytes(raw))
    sm3.put(cX + 0x30, struct.pack("<Q", sX))    # container -> standings
    sm3.put(pX, struct.pack("<Q", fX))           # a pointer to the array
    sm3.put(pX + 8, struct.pack("<Q", cX))       # ...and to the container
    logs3 = []
    fx3 = _read_fixtures_legacy(sm3.read, cal0, logs3.append,
                        regions=sm3.regions(), names=nm3)
    check("v12 loads fixtures with empty calendar capture",
          len(fx3) == 30 and fx3[0] == (20201001, 1100, 1200)
          and fx3[29] == (20201030, 1109, 1201))
    check("v12 direct search logged",
          any("searching memory for the fixture list" in l for l in logs3))
    # count > 0 but every captured index is junk -> same fallback
    sm3.put(cal0, struct.pack("<QI", 0x60030000, 2))
    sm3.put(cal0 + 12, struct.pack("<II", 749809480, 4000000000))
    fx4 = _read_fixtures_legacy(sm3.read, cal0, lambda *a: None,
                        regions=sm3.regions(), names=nm3)
    check("v12 junk-only capture also falls back", len(fx4) == 30)
    # no regions and no capture and no cache -> clean error, not a crash
    _CACHE.clear()
    try:
        _read_fixtures_legacy(sm3.read, 0x60000800, lambda *a: None,
                      regions=None, names=nm3)
        check("v12 no-data error raised", False)
    except GameError as e:
        check("v12 no-data error raised",
              "fixture list was not found" in str(e))
    # --- no calendar capture -> fast failure with instructions ---
    del _CAPTURES[:]
    _HOOK_PAIRS.clear()
    _CACHE.clear()
    del _RUNS[:]
    try:
        read_fixtures(sm3.read, None, lambda *a: None,
                      regions=sm3.regions(), names=nm3)
        check("v32 no calendar hook -> fast failure", False)
    except GameError as e:
        check("v32 no calendar hook -> fast failure",
              "Calendar hook" in str(e))
    try:
        read_fixtures(sm3.read, 0x60000800, lambda *a: None,
                      regions=sm3.regions(), names=nm3)
        check("v32 hook not fired -> fast failure", False)
    except GameError as e:
        check("v32 hook not fired -> fast failure",
              "has not fired" in str(e))
    # --- the hook-call ring ids anchor the list ---
    _HOOK_PAIRS.add((1109, 1201))
    _anchor_set(lambda *a: None)
    check("v32 ring pairs become anchors",
          (1109, 1201) in _ANCHOR["pairs"])
    check("v32 anchor check accepts a listed match",
          _anchor_check([(20201001, 1109, 1201)], lambda *a: None))
    check("v32 anchor check accepts home/away reversed",
          _anchor_check([(20201001, 1201, 1109)], lambda *a: None))
    _ANCHOR["pairs"] = {(7, 8)}
    check("v32 anchor check rejects a missing match",
          not _anchor_check([(20201001, 1109, 1201)], lambda *a: None))
    _HOOK_PAIRS.clear()
    _ANCHOR["pairs"] = set()
    # --- the near-window region clipping ---
    ra = _regions_around([(0x1000, 0x1000), (0x5000, 0x10000)], 0x6000,
                         0x1000)
    check("v32 near-window clipping", ra == [(0x5000, 0x2000)])
    # --- the calendar-chain path loads the fixtures ---
    _CACHE.clear()
    del _RUNS[:]
    fx32 = read_fixtures(read, cal_data, lambda *a: None)
    check("v32 calendar-chain load works", fx32 == fixtures)
    # --- the poll snapshot stores a valid capture, skips empty ones ---
    def read_empty_cal(addr, size, _r=read, _cd=cal_data):
        if _cd <= addr < _cd + 16:
            return b"\x00" * size
        return _r(addr, size)
    _cal_snap_reset()
    check("v34 poll stores a valid capture",
          _cal_snap_update(read, cal_data)
          and _CAL_SNAP["count"] == 2)
    _cal_snap_reset()
    check("v34 poll ignores an empty cave",
          not _cal_snap_update(read_empty_cal, cal_data)
          and _CAL_SNAP["count"] == 0)
    # --- an empty live cave falls back to the stored capture snapshot ---
    _CAL_SNAP["base"] = 0x31000000
    _CAL_SNAP["count"] = 2
    _CAL_SNAP["indices"] = (0, 1)
    _CAL_SNAP["at"] = time.time()
    _CACHE.clear()
    del _RUNS[:]
    fx33 = read_fixtures(read_empty_cal, cal_data, lambda *a: None)
    check("v34 empty live cave uses the stored capture snapshot",
          fx33 == fixtures)
    # --- v35: the queue mirror never empties the live cave ---
    check("v35 queue push is a no-op when only the order differs",
          _push_plan([(1, 2, 0, 0), (3, 4, 0, 5)],
                     [(3, 4, 0, 5), (1, 2, 0, 0)]) == ("noop",))
    check("v35 consumed fix refills by appending only",
          _push_plan([(1, 2, 0, 0)],
                     [(1, 2, 0, 0), (3, 4, 0, 5)])
          == ("append", [(3, 4, 0, 5)]))
    check("v35 removing a fix rewrites in one image",
          _push_plan([(1, 2, 0, 0), (3, 4, 0, 5)], [(1, 2, 0, 0)])
          == ("rewrite", [(1, 2, 0, 0)]))
    check("v35 empty queue on both sides is a no-op",
          _push_plan([], []) == ("noop",))
    # --- v36: valid basePtr but count=0 -> structural read ---
    def read_cal_count0(addr, size, _r=read, _cd=cal_data):
        if _cd + 8 <= addr < _cd + 12:
            return b"\x00" * size
        return _r(addr, size)
    _cal_snap_reset()
    _CACHE.clear()
    del _RUNS[:]
    fx36 = read_fixtures(read_cal_count0, cal_data, lambda *a: None)
    check("v36 empty capture loads by structure", fx36 == fixtures)
    _cal_snap_reset()
    # --- v38: the career cache is used only for the career it proves ---
    class _FakeGame38:
        def __init__(self, readf, cave):
            self.read = readf
            self.cal_cave_addr = cave
    _fg38 = _FakeGame38(read, cal_data - CAL_DATA_OFF)
    _fp38 = (_u64(read(cal_data, 8)), 0x34000000, 0x36000000)
    check("v38 cache identity accepts the career it came from",
          _fixtures_cache_ok(_fg38, fixtures, _fp38, lambda *a: None))
    check("v38 cache identity rejects a different career",
          not _fixtures_cache_ok(
              _fg38, fixtures, (_fp38[0] + 0x1000, _fp38[1], _fp38[2]),
              lambda *a: None))
    check("v38 cache identity rejects a moved fixture array",
          not _fixtures_cache_ok(
              _fg38, fixtures, (_fp38[0], _fp38[1] + 0x1000, _fp38[2]),
              lambda *a: None))
    check("v38 cache identity rejects an identity-less cache",
          not _fixtures_cache_ok(_fg38, fixtures, None, lambda *a: None))
    check("v38 cache identity rejects without the calendar hook",
          not _fixtures_cache_ok(_FakeGame38(read, 0), fixtures, _fp38,
                                 lambda *a: None))
    check("v40 poll stores the fire serial", _CAL_SNAP.get("ser") == 7)
    # --- v39: cup/secondary team table rescue ---
    m39 = _SegMem()
    base39 = m39.add(0x40000000, 0x1000)
    p139 = m39.add(0x41000000, 0x1000)
    wrap39 = m39.add(0x42000000, 0x1000)
    tab39 = m39.add(0x43000000, 0x10000)
    m39.put(base39 + 0x18, struct.pack("<Q", p139))
    m39.put(p139 + 0x40, struct.pack("<Q", wrap39))
    m39.put(wrap39 + 0x30, struct.pack("<Q", tab39))
    for slot, tid in ((100, 241), (101, 110839)):
        rec = bytearray(STAND_REC_SIZE)
        struct.pack_into("<I", rec, STAND_TEAMID_OFF, tid)
        m39.put(tab39 + slot * STAND_REC_SIZE, bytes(rec))
    names39 = {241: "A", 110839: "B"}
    idx39 = []
    still39 = _rescue_unmapped(m39.read, base39,
                               [(20200105, bytes(FIX_REC_SIZE), 100, 101),
                                (20200106, bytes(FIX_REC_SIZE), 102, 103)],
                               names39, idx39, lambda *a: None)
    check("v39 cup-table rescue maps the record",
          idx39 == [(20200105, 241, 110839)])
    check("v39 unmappable record stays unmapped",
          [d for d, _r in still39] == [20200106])
    # --- v37: the hook scans every queue entry, not just entry 0 ---
    check("v37 queue scan first entry keeps the +4",
          CAVE_BLOB[0x128:0x12C] == bytes.fromhex("49 83 c2 04"))
    check("v37 queue scan loop steps 0x10 and skips the +4",
          CAVE_BLOB[0x159:0x15F] == bytes.fromhex("49 83 c2 10 eb cd"))
    _cal_snap_reset()
    del _CAPTURES[:]
    _ANCHOR["pairs"] = set()
    _CACHE.clear()
    del _RUNS[:]
    # --- Load fixtures with NO calendar capture at all ---
    # The loader must work from the career main screen, with the calendar
    # hook never installed (cal_data_addr=None).
    _CACHE.clear()
    del _RUNS[:]
    fx9 = _read_fixtures_legacy(sm3.read, None, lambda *a: None,
                        regions=sm3.regions(), names=nm3)
    check("v24 loads fixtures with no calendar capture at all",
          len(fx9) == 30 and fx9[0] == (20201001, 1100, 1200))
    # --- the second direct load reuses the cache instead of scanning ---
    fx6 = _read_fixtures_legacy(sm3.read, cal0, lambda *a: None,
                        regions=sm3.regions(), names=nm3)
    check("v15 direct load populated the cache",
          _CACHE.get("fix") == fX and _CACHE.get("nfix") == 30)
    logs6 = []
    fx7 = _read_fixtures_legacy(sm3.read, cal0, logs6.append,
                        regions=sm3.regions(), names=nm3)
    check("v15 second direct load reuses the cache",
          any("reusing the cached fixture array" in l for l in logs6)
          and len(fx7) == 30)
    check("v15 cached runs reused",
          any("cached record runs" in l for l in logs6))
    # cache that belongs to another game process is ignored
    _CACHE["pid"] = 111
    _CACHE["cur_pid"] = 222
    r6 = discover_fixtures(sm3.read, sm3.regions(), 0, [], nm3,
                           lambda *a: None)
    check("v15 cache of another pid ignored",
          r6 is not None and r6[0] == fX)
    _CACHE.pop("pid", None)
    _CACHE.pop("cur_pid", None)
    # disk cache round trip (same pid loads, other pid refuses)
    _disk_cache_save(4242, lambda *a: None)
    _CACHE.clear()
    check("v15 disk cache loads for the same pid",
          _disk_cache_load(4242, lambda *a: None)
          and _CACHE.get("fix") == fX and _CACHE.get("nfix") == 30)
    _CACHE.clear()
    check("v15 disk cache refused for another pid",
          not _disk_cache_load(9999, lambda *a: None)
          and not _CACHE.get("fix"))
    import os as _os
    try:
        _os.remove(_disk_cache_path())
    except Exception:
        pass
    _CACHE.clear()
    # --- leagues, competitions, played flag, delete ---
    import random as _r
    _rng = _r.Random(5)
    la = ["Real Madrid", "FC Barcelona", "Atletico Madrid", "Sevilla",
          "Valencia", "Villarreal", "Real Sociedad", "Real Betis",
          "Celta Vigo", "Granada"]
    nmv = {}
    fx = []
    day = 20201001
    for lg, (base, nms) in enumerate(((100, la),
                                      (200, ["Club %d" % i for i in range(10)]))):
        ids = []
        for i, n in enumerate(nms):
            nmv[base + i] = n
            ids.append(base + i)
        k = 0
        for x in ids:
            for y in ids:
                if x != y:
                    k += 1
                    fx.append((20201001 + (k % 28) + (k // 28) * 100 * 0
                               + (k // 56) * 100, x, y))
    fx.append((20201020, 100, 200))
    fx.append((20201021, 101, 201))
    cl13, cn13 = build_leagues(fx, nmv)
    check("v13 two leagues found", len(cn13) == 2)
    check("v13 La Liga named", "La Liga" in cn13)
    check("v13 unknown league named generically",
          any(n.startswith("Other league") for n in cn13))
    inf = classify_fixtures(fx, cl13, cn13)
    check("v13 cross-league fixture is cup/europe",
          inf[(20201020, 100, 200)][0] == CUP_LABEL)
    check("v13 league fixture labelled",
          inf[fx[0]][0] == "La Liga" and inf[fx[0]][1] == set(["La Liga"]))
    rr = []
    for i, f in enumerate(fx[:60]):
        raw = bytearray(40)
        struct.pack_into("<I", raw, FIX_DATE_OFF, f[0])
        if f[0] < 20201015:
            raw[0x24] |= 0x08
        rr.append((f[0], bytes(raw)))
    sp = detect_played_bit([(d, r) for (d, r) in rr])
    check("v13 played flag split date", sp is None or sp >= 20201015)
    flat = []
    for i in range(40):
        raw = bytearray(40)
        d = 20201001 + i if i < 20 else 20201101 + i - 20
        struct.pack_into("<I", raw, FIX_DATE_OFF, d)
        if i < 20:
            raw[0x25] |= 0x01
        flat.append((d, bytes(raw)))
    check("v13 month-boundary split rejected", detect_played_bit(flat) is None)
    mid_ = []
    for i in range(40):
        raw = bytearray(40)
        d = 20201001 + i if i < 20 else 20201001 + i
        d = 20201001 + i if i < 28 else 20201101 + i - 28
        struct.pack_into("<I", raw, FIX_DATE_OFF, d)
        if i < 14:
            raw[0x25] |= 0x01
        mid_.append((d, bytes(raw)))
    check("v13 mid-month played flag found",
          detect_played_bit(mid_) == 20201015)
    e4 = [(1, 2, 3, 4), (5, 6, 7, 8), (9, 10, 11, 12)]
    check("v13 delete middle entry",
          entries_after_delete(e4, 1) == [(1, 2, 3, 4), (9, 10, 11, 12)])
    try:
        entries_after_delete(e4, 5)
        check("v13 delete out of range raises", False)
    except GameError:
        check("v13 delete out of range raises", True)
    # --- club scope ---
    _inf = {(1, 1, 2): ("La Liga", set()), (2, 3, 1): ("La Liga", set()),
            (3, 1, 50): (CUP_LABEL, set()), (4, 1, 51): (CUP_LABEL, set()),
            (5, 50, 51): (CUP_LABEL, set()), (6, 60, 61): (CUP_LABEL, set()),
            (7, 70, 71): ("Other league (X, Y...)", set()),
            (8, 3, 2): ("La Liga", set())}
    _own, _cup = club_scope(_inf, 1)
    check("v17 scope keeps own league", scope_keeps((8, 3, 2), "La Liga", _own, _cup))
    check("v17 scope keeps own cup tie", scope_keeps((3, 1, 50), CUP_LABEL, _own, _cup))
    check("v17 scope keeps group mates", scope_keeps((5, 50, 51), CUP_LABEL, _own, _cup))
    check("v17 scope drops foreign cup", not scope_keeps((6, 60, 61), CUP_LABEL, _own, _cup))
    check("v17 scope drops other league",
          not scope_keeps((7, 70, 71), "Other league (X, Y...)", _own, _cup))
    # --- team-name resolution ---
    names16 = {241: "FC Barcelona", 243: "Real Madrid", 45: "Real Betis",
               6987: "Barcelona SC", 999: "FC Barcelona B"}
    fc16 = {241: 40, 243: 40, 45: 34, 6987: 0, 999: 0}
    check("v16 folded exact match wins",
          match_teams("fc barcelona", names16, fc16)[0][0] == 241)
    check("v16 fragment picks most-played team",
          match_teams("barcelona", names16, fc16)[0][0] == 241)
    check("v16 substring without word boundary still matches",
          match_teams("beti", names16, fc16)[0][0] == 45)
    check("v16 best_team detects a tie",
          best_team(match_teams("barcelona", {1: "Barcelona A",
                                              2: "Barcelona B"})) is None)
    check("v16 parse plain name",
          parse_team_field("FC Barcelona", names16, fc16) == 241)
    check("v16 parse dropdown string",
          parse_team_field("Real Madrid (id 243)", names16, fc16) == 243)
    check("v16 parse plain id",
          parse_team_field(" 241 ", names16, fc16) == 241)
    check("v16 parse hex id", parse_team_field("0xF1", names16) == 0xF1)
    check("v16 parse ANY", parse_team_field("any", names16) == WILDCARD)
    check("v16 parse empty", parse_team_field("", names16) == WILDCARD)
    _amb = False
    try:
        parse_team_field("barcelona", {1: "Barcelona A", 2: "Barcelona B"})
    except ValueError:
        _amb = True
    check("v16 ambiguous name rejected in score fields", _amb)
    _unk = False
    try:
        parse_team_field("zzzz no such team", names16)
    except ValueError:
        _unk = True
    check("v16 unknown name rejected in score fields", _unk)
    # --- league -> club dropdown + saved queue ---
    lo18 = {t: cn13[c] for t, c in cl13.items()}
    labs = league_team_labels(lo18, "La Liga", nmv)
    check("v18 league dropdown lists its teams",
          len(labs) == 10 and "Real Madrid (id 100)" in labs)
    check("v18 (all) lists every league team",
          len(league_team_labels(lo18, ALL_TXT, nmv)) == 20)
    check("v18 unknown league lists nothing",
          league_team_labels(lo18, "No Such League", nmv) == [])
    names18 = {241: "FC Barcelona", 45: "Real Betis"}
    q18 = [(241, 110839, 3, 0), (WILDCARD, 45, 0, 1)]
    queue_file_save(q18, names18, lambda *a: None)
    sv = queue_file_load(lambda *a: None)
    check("v18 queue file round trip", [tuple(x[:4]) for x in sv] == q18)
    check("v18 names recorded", sv[0][4] == "FC Barcelona"
          and sv[0][5] is None and sv[1][4] is None
          and sv[1][5] == "Real Betis")
    r18, p18 = queue_resolve_saved(sv, names18, None, lambda *a: None)
    check("v18 same career keeps ids", r18 == q18 and not p18)
    names18b = {241: "Some Other Club", 555: "FC Barcelona",
                45: "Real Betis"}
    r18, p18 = queue_resolve_saved(sv, names18b, None, lambda *a: None)
    check("v18 new career remaps by name",
          r18 == [(555, 110839, 3, 0), (WILDCARD, 45, 0, 1)] and not p18)
    sv2 = [(241, 110839, 1, 1, "FC Barcelona", "SD Huesca")]
    r18, p18 = queue_resolve_saved(sv2, {241: "X FC", 110839: "Y FC"},
                                   None, lambda *a: None)
    check("v18 unresolvable team dropped",
          r18 == [] and p18 == ["FC Barcelona", "SD Huesca"])
    import os as _os18
    try:
        _os18.remove(_queue_path())
    except Exception:
        pass
    _CACHE.clear()
    # --- cached fixture array with a stale/missing standings list ---
    # Calendar capture unusable (count=0), cached fixture array reused,
    # cached standings pointer stale (None). The standings-index mapping
    # must be skipped and the load must go via the cached slot table
    # instead (a None pointer used to crash that mapping).
    _CACHE.clear()
    del _RUNS[:]
    sm5 = _SegMem()
    sm5.add(0x70000000, 0x100000)
    cal5 = 0x70000000
    sm5.put(cal5, struct.pack("<QI", 0, 0))       # no calendar capture
    fB5, sB5 = 0x70010000, 0x70040000
    STR5 = 0x30
    nm5 = {1000 + s: "Team%d" % s for s in range(20)}
    for s in range(20):
        sm5.put(sB5 + s * STR5, struct.pack("<I", 1000 + s))
    for i in range(20):
        raw = bytearray(FIX_REC_SIZE)
        struct.pack_into("<I", raw, FIX_DATE_OFF, 20201001 + i)
        struct.pack_into("<H", raw, 0x1A, i % 10)
        struct.pack_into("<H", raw, 0x1E, 10 + i % 10)
        sm5.put(fB5 + i * FIX_REC_SIZE, bytes(raw))
    # an extra run (cup/europe): 9 real records + 1 text-overwritten record
    # whose date is still valid and whose slot fields stayed small, exactly
    # the kind of junk a real dump shows ('DES', 'tile', 'Insta', '<prop')
    jB5 = 0x70020000
    for i in range(10):
        if i < 9:
            raw = bytearray(FIX_REC_SIZE)
            struct.pack_into("<I", raw, FIX_DATE_OFF, 20201101 + i)
            struct.pack_into("<H", raw, 0x1A, i % 5)
            struct.pack_into("<H", raw, 0x1E, 5 + i % 5)
        else:
            raw = bytearray(FIX_REC_SIZE)        # zeros: not printable
            raw[4:20] = b"DES-tile-Insta<p"      # 16 printable bytes
            raw[0x18:0x1A] = b"ro"               # 2 more = 18 of 36 = 0.5
            raw[0x22:0x23] = b"p"                # 19 of 36 > 0.5, word 'tile'
            struct.pack_into("<I", raw, FIX_DATE_OFF, 20201110)
            struct.pack_into("<H", raw, 0x1A, 3)
            struct.pack_into("<H", raw, 0x1E, 7)
        sm5.put(jB5 + i * FIX_REC_SIZE, bytes(raw))
    _jr = bytes(sm5.read(jB5 + 9 * FIX_REC_SIZE, FIX_REC_SIZE))
    check("v19 crafted junk record passes the old check",
          _rec_ok(_jr) and _rec_texty(_jr))
    check("v19 real record not mistaken for text",
          not _rec_texty(sm5.read(fB5, FIX_REC_SIZE)))
    _CACHE.update(fix=fB5, stand=None, nfix=20, slot=(sB5, STR5))
    _SLOTNORM["mask"], _SLOTNORM["delta"] = 0xFFFFFFFF, 0
    logs5 = []
    try:
        fx5 = _read_fixtures_legacy(sm5.read, cal5, logs5.append,
                            regions=sm5.regions(), names=nm5)
        _crashed = None
    except Exception as e:                          # noqa: BLE001
        fx5, _crashed = [], e
    check("v19 stale standings: no crash", _crashed is None)
    check("v19 fixtures load via the slot table",
          len(fx5) == 29 and fx5[0] == (20201001, 1000, 1010)
          and (20201101, 1000, 1005) in fx5)
    check("v19 standings skip logged",
          any("standings-index mapping skipped" in l for l in logs5))
    check("v19 junk record skipped and counted",
          any("text/junk skipped" in l for l in logs5))
    check("v19 junk fixture not in the list",
          (20201110, 1003, 1007) not in fx5)
    _CACHE.clear()
    # --- queue as a 16-entry cave window ---
    check("v19 cave window constants", MAX_ENTRIES == 16 and MAX_FIXES == 100)
    pend19 = [(1, 2, 1, 0), (3, 4, 2, 0)] + [(100 + i, 200 + i, 0, 1)
                                             for i in range(18)]
    p19, w19 = queue_after_consume(pend19, [(1, 2, 1, 0)])
    check("v19 consumed fix leaves the pending list",
          (1, 2, 1, 0) not in p19 and len(p19) == 19)
    check("v19 cave window refills from the waiting list",
          len(w19) == 16 and w19[0] == (3, 4, 2, 0)
          and w19[15] == (100 + 14, 200 + 14, 0, 1))
    p19, w19 = queue_after_consume(pend19, [(999, 999, 0, 0)])
    check("v19 unknown consumed entry leaves the list unchanged",
          len(p19) == 20 and len(w19) == 16)
    p19, w19 = queue_after_consume([(1, 2, 1, 0), (1, 2, 1, 0)],
                                   [(1, 2, 1, 0)])
    check("v19 duplicate fix consumed one at a time",
          p19 == [(1, 2, 1, 0)])
    # --- all 100 queue entries survive save/load and restore limiting ---
    q21 = [(1000 + i, 2000 + i, i % 6, (i + 1) % 6) for i in range(100)]
    queue_file_save(q21, {}, lambda *a: None)
    saved21 = queue_file_load(lambda *a: None)
    resolved21, dropped21, _ = queue_restore_entries(
        saved21, [], {}, None, lambda *a: None)
    restored21 = [tuple(e) for e in resolved21[:MAX_FIXES]]
    check("v21 queue cap is 100", MAX_FIXES == 100)
    check("v21 all 100 fixes save and load",
          [tuple(e[:4]) for e in saved21] == q21)
    check("v21 all 100 saved fixes restore",
          restored21 == q21 and not dropped21)
    cave21 = q21[:MAX_ENTRIES]
    restored_cave21, dropped_cave21, matched_cave21 = queue_restore_entries(
        saved21, cave21, {}, None, lambda *a: None)
    check("v21 full saved queue restored when cave matches its window",
          matched_cave21 and restored_cave21 == q21 and not dropped_cave21)
    restored_after_consume21, _dropped_after_consume21, matched_after_consume21 = (
        queue_restore_entries(saved21, q21[7:7 + MAX_ENTRIES], {}, None,
                              lambda *a: None))
    check("v21 consumed prefix is dropped while waiting fixes are restored",
          matched_after_consume21 and restored_after_consume21 == q21[7:]
          and not _dropped_after_consume21)
    try:
        _os18.remove(_queue_path())
    except Exception:
        pass
    _CACHE.clear()
    # --- orphaned-hook footprint scanner ---
    _mod23 = bytearray(0x2000)
    _site23 = 0x140
    _cave23 = 0x50000000
    _mod23[_site23] = 0xE9
    struct.pack_into("<i", _mod23, _site23 + 1,
                     _cave23 - (0x10000000 + _site23 + 5))
    _mod23[_site23 + 5] = 0x90
    check("v23 orphan jmp footprint found",
          list(find_orphan_jmps(bytes(_mod23), 0x10000000, HOOK_LEN))
          == [(0x10000000 + _site23, _cave23)])
    _mod23[_site23 + 5] = 0x00
    check("v23 orphan jmp needs the NOP pad",
          not list(find_orphan_jmps(bytes(_mod23), 0x10000000, HOOK_LEN)))
    check("v23 signatures are wildcard-free (usable as restore bytes)",
          len(AOB_PATTERN) == HOOK_LEN and len(CAL_AOB) == CAL_HOOK_LEN)
    # --- tolerant played-flag detection ---
    def _mkrec20(d, played, junk=False):
        raw = bytearray(FIX_REC_SIZE)
        struct.pack_into("<I", raw, FIX_DATE_OFF, d)
        struct.pack_into("<H", raw, FIX_HOMEIDX_OFF, 100)
        struct.pack_into("<H", raw, FIX_AWAYIDX_OFF, 200)
        if played:  # byte pattern of his played 05/07/2020 records
            raw[0x1C], raw[0x1D] = 0x04, 0xFF
            raw[0x20], raw[0x21] = 0x00, 0xFF
            raw[0x22] = 0x01
        else:       # byte pattern of his unplayed records
            raw[0x1C], raw[0x1D] = 0xFF, 0xFF
            raw[0x20], raw[0x21] = 0xFF, 0xFF
            raw[0x22] = 0x00
        if junk:    # text fragment, like his 17/10 records
            raw[0x0C:0x10] = b"Inst"
            raw[0x23:0x27] = b"oper"
        return bytes(raw)
    def _season20(start, count):
        out, d = [], start
        for _i in range(count):
            out.append(d)
            d += 1
            if d % 100 > 28:
                d = (d // 100 + 1) * 100 + 1
            if (d // 100) % 100 > 12:
                d = (d // 10000 + 1) * 10000 + 101
        return out
    # (a) season start: 12 played in July, 600 unplayed from 02/08 on.
    # The strict month-boundary and minimum-side rules reject this; the
    # tolerant split must still find the date.
    recs20 = [(d, _mkrec20(d, True)) for d in _season20(20200705, 12)]
    recs20 += [(d, _mkrec20(d, False)) for d in _season20(20200802, 600)]
    check("v20 season-start date detected across a month boundary",
          detect_played_bit(recs20) == 20200802)
    # (b) mid-season with junk records (unplayed pattern) inside the
    # played range, like a real career: no clean split exists here.
    recs20 = [(d, _mkrec20(d, True)) for d in _season20(20200705, 130)]
    recs20 += [(d, _mkrec20(d, False, junk=True))
               for d in _season20(20201017, 25)]
    recs20 += [(d, _mkrec20(d, False)) for d in _season20(20201202, 645)]
    check("v20 date detected despite junk records",
          detect_played_bit(recs20) == 20201202)
    # (c) two different bits split cleanly at two different dates with
    # equal support: ambiguous, must not guess.
    recs20 = []
    for i, d in enumerate(_season20(20201001, 40)):
        raw = bytearray(FIX_REC_SIZE)
        struct.pack_into("<I", raw, FIX_DATE_OFF, d)
        if i < 20:
            raw[0x22] |= 0x01   # 'flag' A: split at the 21st date
        if i < 25:
            raw[0x10] |= 0x02   # 'flag' B: split at the 26th date
        recs20.append((d, bytes(raw)))
    check("v20 conflicting splits rejected",
          detect_played_bit(recs20) is None)
    # --- v38: a split that marks nearly the whole schedule played is a
    # data pattern, not a played flag (an Atlanta career hid 547 of
    # 552 fixtures behind a wrong auto-today) ---
    recs38 = []
    for i, d in enumerate(_season20(20200101, 100)):
        raw = bytearray(FIX_REC_SIZE)
        struct.pack_into("<I", raw, FIX_DATE_OFF, d)
        if i < 97:
            raw[0x21] |= 0x04
            raw[0x22] |= 0x01
        recs38.append((d, bytes(raw)))
    check("v38 near-total split rejected",
          detect_played_bit(recs38) is None)
    recs38b = []
    for i, d in enumerate(_season20(20200101, 100)):
        raw = bytearray(FIX_REC_SIZE)
        struct.pack_into("<I", raw, FIX_DATE_OFF, d)
        if i < 50:
            raw[0x21] |= 0x04
            raw[0x22] |= 0x01
        recs38b.append((d, bytes(raw)))
    check("v38 mid-season split still accepted",
          detect_played_bit(recs38b) == recs38b[50][0])
    # --- v39: a skipped near-total candidate must not hide the real
    # flag behind it (Atlanta: bogus 12/10/2021 hid real 05/01/2020) ---
    recs39 = []
    for i, d in enumerate(_season20(20200101, 100)):
        raw = bytearray(FIX_REC_SIZE)
        struct.pack_into("<I", raw, FIX_DATE_OFF, d)
        if i < 97:
            raw[0x21] = 0xFF
        if i < 30:
            raw[0x22] |= 0x03
        recs39.append((d, bytes(raw)))
    check("v39 next candidate used after a near-total skip",
          detect_played_bit(recs39) == recs39[30][0])
    # (d) single byte splitting exactly on a month boundary is still
    # rejected (can be a month field, not a played flag) - covered by
    # the month-boundary check above.
    # --- hook-template fixture learning ---
    import os as _os0
    _lp0 = _layout_path()
    _pre0 = open(_lp0, "rb").read() if _os0.path.exists(_lp0) else None
    _CAPTURES.clear()
    _CACHE.pop("tmpl", None)
    sm26 = _SegMem()
    heap26 = sm26.add(0x50000000, 0x800000)
    far26 = sm26.add(0x61000000, 0x100000)
    nm26 = {1000 + 7 * k: "TT%d" % k for k in range(60)}
    idl26 = sorted(nm26)[:20]
    STR26 = 0x1C0
    DOFF26 = 0x40
    base26 = heap26 + 0x1000
    dates26 = _season20(20200805, 300)
    fix26 = []
    di = 0
    for i in range(20):
        for j in range(i + 1, 20):
            fix26.append((dates26[di % len(dates26)], idl26[i], idl26[j]))
            di += 1
    for i in range(20):
        for j in range(i + 1, 20):
            fix26.append((dates26[di % len(dates26)], idl26[j], idl26[i]))
            di += 1
    cup26 = far26 + 0x800
    for k in range(40):
        h = idl26[k % 20]
        a = idl26[(k * 7 + 5) % 20]
        if h == a:
            a = idl26[(k * 7 + 6) % 20]
        d = dates26[k]
        pos = cup26 + k * STR26
        sm26.put(pos, struct.pack("<Q", 0x7FFE12345678))
        sm26.put(pos + DOFF26, struct.pack("<I", d))
        sm26.put(pos + 0x134, struct.pack("<II", h, a))
        fix26.append((d, h, a))
    for i, (d, h, a) in enumerate(fix26[:380]):
        pos = base26 + i * STR26
        sm26.put(pos, struct.pack("<Q", 0x7FFE12345678))
        sm26.put(pos + DOFF26, struct.pack("<I", d))
        sm26.put(pos + 0x134, struct.pack("<II", h, a))
    r13_26 = base26 + 100 * STR26
    d100, h100, a100 = fix26[100]
    win26 = sm26.read(r13_26 - CAP_BACK, CAP_BACK + CAP_FWD)
    pre26 = _u32(win26, CAP_BACK + 0x130)
    post26 = _u32(win26, CAP_BACK + 0x13c)
    cap26 = _capture_from_diag(sm26.read, r13_26, h100, a100, pre26,
                               post26, lambda *a: None)
    check("v26 capture validation accepts the hook record",
          cap26 is not None and cap26["fresh"])
    check("v26 capture validation rejects a stale record",
          _capture_from_diag(sm26.read, r13_26, h100, a100 + 1, pre26,
                             post26, lambda *a: None) is None)
    check("v26 capture validation rejects a bad pointer",
          _capture_from_diag(sm26.read, 0x40, h100, a100, pre26, post26,
                             lambda *a: None) is None)
    _CAPTURES.append(cap26)
    cap26b = _capture_from_diag(sm26.read, base26 + 200 * STR26,
                                fix26[200][1], fix26[200][2],
                                _u32(sm26.read(base26 + 200 * STR26 - CAP_BACK,
                                               CAP_BACK + CAP_FWD),
                                     CAP_BACK + 0x130),
                                _u32(sm26.read(base26 + 200 * STR26 - CAP_BACK,
                                               CAP_BACK + CAP_FWD),
                                     CAP_BACK + 0x13c),
                                lambda *a: None)
    _CAPTURES.append(cap26b)
    offs26 = _captures_date_offsets(_CAPTURES)
    check("v26 date candidates include the true date field",
          DOFF26 in offs26)
    check("v26 stride probe finds the record array",
          _probe_stride(sm26.read, r13_26, STR26, nm26) == 6)
    check("v26 stride probe rejects a wrong stride",
          _probe_stride(sm26.read, r13_26, STR26 + 8, nm26) == 0)
    picked26 = _pick_date_offset(sm26.read, r13_26, STR26, offs26,
                                 lambda *a: None)
    check("v26 date offset picked", picked26 == DOFF26)
    walked26 = _walk_array(sm26.read, r13_26, STR26, nm26, DOFF26,
                           lambda *a: None)
    check("v26 array walk finds the whole array (%d/380)" % len(walked26),
          len(walked26) == 380)
    found26 = _scan_template(sm26.read, sm26.regions(), offs26, nm26,
                             lambda *a: None)
    check("v26 template scan finds both arrays (%d/420)"
          % len(found26.get(DOFF26, {})),
          len(found26.get(DOFF26, {})) == 420
          and found26[DOFF26].get(r13_26) == (d100, h100, a100))
    out26 = _fixtures_hook_template(sm26.read, sm26.regions(), nm26,
                                    lambda *a: None, 0)
    check("v26 hook-template builds the fixture list",
          out26 is not None and len(out26) == 420
          and (d100, h100, a100) in out26)
    check("v26 capture_today from the learned date field",
          capture_today() == d100
          or capture_today() == fix26[200][0])
    # --- saved layout ---
    import os as _os27, tempfile as _tf27
    _lp27 = _layout_path()
    _bk27 = None
    if _os27.path.exists(_lp27):
        _bk27 = open(_lp27, "rb").read()
        _os27.remove(_lp27)
    _L = lambda *a: None
    _EXE["base"], _EXE["size"] = 0, 0
    check("v27 no layout file -> load none", _layout_load(_L) is None)
    _CAPTURES.clear()
    _CAPTURES.extend([cap26, cap26b])
    out27a = _fixtures_hook_template(sm26.read, sm26.regions(), nm26, _L, 0)
    check("v27 hook flow still works and saves layout",
          out27a is not None and _os27.path.exists(_lp27))
    lay27 = _layout_load(_L)
    check("v27 saved layout holds date field and stride",
          lay27 is not None and lay27["date_off"] == DOFF26
          and lay27["stride"] == STR26)
    _CAPTURES.clear()
    _CACHE.clear()
    out27b = _fixtures_hook_template(sm26.read, sm26.regions(), nm26, _L, 0)
    check("v27 saved layout finds fixtures with no capture (%s)"
          % (len(out27b) if out27b else None),
          out27b is not None and len(out27b) == 420
          and (d100, h100, a100) in out27b)
    nomatch27 = _SegMem()
    nomatch27.add(0x50000000, 0x100000)
    check("v27 saved layout on empty memory -> None",
          _fixtures_hook_template(nomatch27.read, nomatch27.regions(),
                                  nm26, _L, 0) is None)
    # garbage: records with the right date field but random teams that
    # play themselves must be rejected
    gm27 = _SegMem()
    gh27 = gm27.add(0x50000000, 0x100000)
    for i in range(300):
        t = idl26[i % 20]
        gm27.put(gh27 + i * STR26 + DOFF26, struct.pack("<I", 20200901))
        gm27.put(gh27 + i * STR26 + 0x134, struct.pack("<II", t, t))
    check("v27 self-play garbage rejected",
          _fixtures_hook_template(gm27.read, gm27.regions(), nm26, _L, 0)
          is None)
    # records not on a stride (scattered) must be rejected
    sm27 = _SegMem()
    sh27 = sm27.add(0x50000000, 0x400000)
    for i in range(120):
        h, a = idl26[i % 20], idl26[(i * 3 + 1) % 20]
        if h == a:
            a = idl26[(i * 3 + 2) % 20]
        pos = sh27 + i * (STR26 * 3 + 8 * (i % 5))
        sm27.put(pos + DOFF26, struct.pack("<I", dates26[i]))
        sm27.put(pos + 0x134, struct.pack("<II", h, a))
    check("v27 unstrided scatter rejected",
          _fixtures_hook_template(sm27.read, sm27.regions(), nm26, _L, 0)
          is None)
    for bad in ({"format": 2}, {"format": 1, "date_off": 3},
                {"format": 1, "date_off": 0x40, "stride": 5,
                 "home_off": 0x134, "away_off": 0x138}):
        check("v27 invalid layout dict rejected", not _layout_valid(bad))
    if _os27.path.exists(_lp27):
        _os27.remove(_lp27)
    if _pre0 is not None:   # leave the user's real layout file untouched
        open(_lp27, "wb").write(_pre0)
    _CAPTURES.clear()
    _CACHE.pop("tmpl", None)
    _CACHE.clear()
    _SLOTNORM["mask"], _SLOTNORM["delta"] = 0xFFFFFFFF, 0
    print("selftest:", "OK" if ok else "FAILED")
    return 0 if ok else 1


def date_str(v):
    s = "%08d" % v
    if v <= 19000000 or v > 21000000:
        return "??/??/????"
    return "%s/%s/%s" % (s[6:8], s[4:6], s[0:4])


class GameError(Exception):
    pass


class LoadCancelled(GameError):
    """Raised at load checkpoints when the user clicked Cancel
    (or closed the window) while a load was running."""


# ---------------------------------------------------------------------------
# Memory-walking logic (platform independent; testable without the game)
# ---------------------------------------------------------------------------
def _u16(b, o=0):
    return struct.unpack_from("<H", b, o)[0]


def _u32(b, o=0):
    return struct.unpack_from("<I", b, o)[0]


def _s32(b, o=0):
    return struct.unpack_from("<i", b, o)[0]


def _u64(b, o=0):
    return struct.unpack_from("<Q", b, o)[0]


def _scan_wild(read, base, size, bs, mask):
    hits = []
    chunk = 1024 * 1024
    overlap = 64
    addr = base
    carry = b""
    while addr < base + size:
        want = min(chunk, base + size - addr)
        data = carry + read(addr, want)
        start = 0
        while True:
            i = find_wild(data, bs, mask, start)
            if i < 0:
                break
            hits.append(addr - len(carry) + i)
            start = i + 1
        carry = data[-overlap:]
        addr += want
    return hits


def read_team_names(read, exe_base, exe_size, log):
    """Resolve id -> name from the game's teams db table.
    read(addr, size) -> bytes covering [exe_base, exe_base+exe_size).
    Raises GameError on failure."""
    bs, mask = parse_aob_wild(DBBASE_AOB)
    hits = _scan_wild(read, exe_base, exe_size, bs, mask)
    if not hits:
        raise GameError("DatabaseBasePtr signature not found; team names "
                        "unavailable (team IDs still work).")
    if len(hits) > 1:
        log("WARNING: %d DatabaseBasePtr hits: %s. Using the first." %
            (len(hits), ", ".join("0x%X" % h for h in hits)))
    addr = hits[0]
    db_base_ptr = addr + 8 + _s32(read(addr + 4, 4))
    root = _u64(read(db_base_ptr, 8))
    db_one = _u64(read(_u64(read(root + 0x10, 8)) + 0x390, 8))
    teams_tbl = _u64(read(_u64(read(db_one + 0xE8, 8)) + 0x28, 8))
    first = _u64(read(teams_tbl + TBL_FIRST_RECORD, 8))
    rec_size = _u32(read(teams_tbl + TBL_RECORD_SIZE, 4))
    written = _u16(read(teams_tbl + TBL_WRITTEN, 2))
    if not (0x40 <= rec_size <= 0x400) or not (0 < written < 6000):
        raise GameError("teams table looks wrong (rec_size=0x%X written=%d); "
                        "team names unavailable (team IDs still work)."
                        % (rec_size, written))
    log("teams table: %d records x 0x%X bytes at 0x%X" % (written, rec_size, first))
    names = {}
    CHUNK = 512
    for off in range(0, written, CHUNK):
        n = min(CHUNK, written - off)
        raw = read(first + off * rec_size, n * rec_size)
        for i in range(n):
            rec = raw[i * rec_size:(i + 1) * rec_size]
            if rec[rec_size - 1] & 0x80:
                continue  # deleted record
            tid = ((_u64(rec, TEAMID_OFF) >> TEAMID_STARTBIT)
                   & ((1 << TEAMID_DEPTH) - 1)) + 1
            name = rec[TEAMNAME_OFF:TEAMNAME_OFF + TEAMNAME_MAX]
            name = name.split(b"\x00")[0].decode("utf-8", "replace").strip()
            if name:
                names[tid] = name
    log("loaded %d team names" % len(names))
    return names


def _plausible_ptr(p):
    return 0x10000 <= p <= 0x00007FFFFFFFFFFF


def _date_ok(d):
    if not 20180101 <= d <= 20401231:
        return False
    return 1 <= (d // 100) % 100 <= 12 and 1 <= d % 100 <= 31


# ---------------------------------------------------------------------------
# self-discovery of the fixture list (does not trust the CT layout)
# ---------------------------------------------------------------------------
OFFS = tuple(range(0x20, 0x98, 8))
_META = {}   # (date, home, away) -> raw 0x28-byte record
_RUNS = []   # (record base, count) of every run of dated 0x28-byte records
_DATE_RE = re.compile(rb"[\x33-\x37]\x01")
IDX_MAX = 20000      # real fixture indices are small; bigger ones are junk
_CACHE = {}



def _app_dir():
    """Folder the tool's data files live in: next to the .exe when it is
    a frozen (PyInstaller) build, next to the script otherwise. Using
    __file__ alone points into the extractor's temp dir for a one-file
    exe, and everything saved there is deleted when the tool closes -
    which is why saved files never survived a restart of the exe."""
    import os
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except NameError:
        return os.getcwd()


def _cache_fresh():
    """True when the cache belongs to the currently attached game process
    (or no process tracking is in use, e.g. the selftest)."""
    pid = _CACHE.get("pid")
    return pid is None or pid == _CACHE.get("cur_pid")


def _cache_ok_direct(read, c, ok):
    """Validate a cached direct-discovery result (no calendar indices):
    sample the cached run and check the records are still real fixture
    records; re-check the standings list when one was cached. Returns
    (fixture_base, standings_or_None, idxs) or None."""
    fb, sb, n = c.get("fix"), c.get("stand"), c.get("nfix")
    if not fb or not n:
        return None
    step = max(1, n // 40)
    total = good = 0
    slots = set()
    for i in range(0, n, step):
        try:
            raw = read(fb + i * FIX_REC_SIZE, FIX_REC_SIZE)
        except GameError:
            return None
        total += 1
        if _rec_ok(raw):
            good += 1
            slots.add(_u16(raw, FIX_HOMEIDX_OFF))
            slots.add(_u16(raw, FIX_AWAYIDX_OFF))
    if total < 5 or good < 0.9 * total:
        return None
    if sb and not _stand_ok(read, sb, sorted(slots), ok):
        sb = None
    return fb, sb, list(range(n))


def _disk_cache_path():
    import os
    return os.path.join(_app_dir(), "matchfixer_cache.json")


def _disk_cache_load(pid, log):
    import json
    try:
        with open(_disk_cache_path(), "r", encoding="utf-8") as f:
            c = json.load(f)
    except Exception:
        return False
    if not isinstance(c, dict) or c.get("pid") != pid:
        return False
    if not c.get("fix"):
        return False
    _CACHE.update(fix=c.get("fix"), stand=c.get("stand"),
                  nfix=c.get("nfix"),
                  runs=[tuple(x) for x in c.get("runs", [])], pid=pid)
    if c.get("slot"):
        _CACHE["slot"] = (c["slot"][0], c["slot"][1])
        _SLOTNORM["mask"], _SLOTNORM["delta"] = c["slot"][2], c["slot"][3]
    if c.get("fix"):
        log("loaded the cached fixture-list location from "
            "matchfixer_cache.json (saved by an earlier run of this tool "
            "for the same game process)")
    return True


def _disk_cache_save(pid, log):
    import json
    if not _CACHE.get("fix"):
        return
    try:
        c = {"pid": pid, "fix": _CACHE.get("fix"),
             "stand": _CACHE.get("stand"), "nfix": _CACHE.get("nfix"),
             "runs": [list(x) for x in _CACHE.get("runs", [])]}
        if _CACHE.get("slot"):
            _CACHE["slot"] = tuple(_CACHE["slot"])
            c["slot"] = [_CACHE["slot"][0], _CACHE["slot"][1],
                         _SLOTNORM["mask"], _SLOTNORM["delta"]]
        with open(_disk_cache_path(), "w", encoding="utf-8") as f:
            json.dump(c, f)
    except Exception as e:
        log("could not save the fixture-list cache: %s" % e)


def _fixtures_cache_path():
    import os
    return os.path.join(_app_dir(), "matchfixer_fixtures.json")


def _career_fingerprint(names):
    """Stable id for one career save: the team-id -> name map. Team ids
    are stable within a career, so this only matches while the same
    career is loaded in the game."""
    import hashlib
    raw = ";".join("%d:%s" % (t, names[t]) for t in sorted(names))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _fixtures_cache_save(fixtures, names, today, log, career_fp=None):
    """Cache the loaded fixture list for this career, so the next run
    can show it right away without simming a day first. career_fp is
    the career's identity - the live chain fingerprint (basePtr,
    fixture array, standings) this list was read from - checked again
    before the cache is used."""
    import json
    if not fixtures or not names:
        return
    try:
        d = {"fingerprint": _career_fingerprint(names),
             "career_fp": [int(x) for x in career_fp]
                          if career_fp else None,
             "saved": time.strftime("%Y-%m-%d %H:%M"),
             "today": today,
             "fixtures": [[int(d_), int(h), int(a)]
                          for (d_, h, a) in fixtures]}
        with open(_fixtures_cache_path(), "w", encoding="utf-8") as f:
            json.dump(d, f)
        log("career cache saved: %d fixtures -> "
            "matchfixer_fixtures.json" % len(fixtures))
    except Exception as e:
        log("could not save the career cache: %s" % e)


def _fixtures_cache_load(names, log):
    """Return (fixtures, today) from the career cache, or None when
    there is no cache or it belongs to a different career."""
    import json
    if not names:
        return None
    try:
        with open(_fixtures_cache_path(), "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return None
    if not isinstance(d, dict) \
            or d.get("fingerprint") != _career_fingerprint(names):
        return None
    out = []
    for e in d.get("fixtures") or []:
        try:
            out.append((int(e[0]), int(e[1]) & 0xFFFFFFFF,
                        int(e[2]) & 0xFFFFFFFF))
        except Exception:
            pass
    if not out:
        return None
    today = d.get("today")
    try:
        today = int(today) if today else None
    except Exception:
        today = None
    log("career cache found: %d fixtures saved on %s"
        % (len(out), d.get("saved") or "unknown date"))
    return out, today


def _fixtures_cache_career_fp():
    """The career identity the fixture cache was saved with (None when
    the cache is older than this version or carries none)."""
    import json
    try:
        with open(_fixtures_cache_path(), "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return None
    try:
        fp = [int(x) for x in (d.get("career_fp") or [])]
    except Exception:
        return None
    return fp if len(fp) == 3 and all(fp) else None


def _fixtures_cache_ok(game, fixtures, stored_fp, log):
    """True only when the fixture cache provably belongs to the career
    loaded in the game right now. The team-name table is identical in
    every career, so it cannot tell careers apart. The identity is the
    live chain fingerprint - basePtr, fixture array and standings
    pointers, all re-read from the game - plus a probe of the first
    live fixture records against the cached list. Any doubt -> False,
    and the caller reads the live list instead, so a career never
    shows another career's fixtures."""
    if not stored_fp:
        log("career cache has no career identity (saved by an older "
            "version); ignoring it - reading the live list")
        return False
    if game is None or not getattr(game, "cal_cave_addr", None):
        log("the Calendar hook is not installed, so the career cache "
            "cannot be checked against the loaded career; ignoring it "
            "- reading the live list")
        return False
    try:
        bp = _u64(game.read(game.cal_cave_addr + CAL_DATA_OFF, 8))
    except GameError:
        bp = 0
    if not bp and _CAL_SNAP["base"]:
        bp = _CAL_SNAP["base"]
    if not bp:
        log("the calendar hook has not fired yet, so the career cache "
            "cannot be checked against the loaded career; ignoring it "
            "- reading the live list")
        return False
    try:
        p1 = _u64(game.read(bp + 0x18, 8))
        fl = _u64(game.read(p1 + 0x60, 8))
        arr = _u64(game.read(fl + 0x30, 8))
        sl = _u64(game.read(p1 + 0x88, 8))
        st = _u64(game.read(sl + 0x30, 8))
        if not all(map(_plausible_ptr, (p1, fl, arr, sl, st))):
            raise GameError("the calendar chain looks wrong")
        if tuple(stored_fp) != (bp, arr, st):
            log("the career cache belongs to a different career or an "
                "older game session (career identity changed); "
                "ignoring it - reading the live list")
            return False
        fset = set(fixtures)
        hit = 0
        probed = 0
        for i in range(6):
            try:
                raw = game.read(arr + i * FIX_REC_SIZE, FIX_REC_SIZE)
                d = _u32(raw, FIX_DATE_OFF)
                h = _u32(game.read(
                    st + _u16(raw, FIX_HOMEIDX_OFF) * STAND_REC_SIZE
                    + STAND_TEAMID_OFF, 4))
                a = _u32(game.read(
                    st + _u16(raw, FIX_AWAYIDX_OFF) * STAND_REC_SIZE
                    + STAND_TEAMID_OFF, 4))
            except GameError:
                break
            probed += 1
            if (d, h, a) in fset:
                hit += 1
        if hit >= 2:
            return True
        log("the live fixtures behind the saved career identity are "
            "not the cached ones (%d of %d probed match); ignoring "
            "the cache - reading the live list" % (hit, probed))
        return False
    except GameError as e:
        log("could not verify the career cache against the game (%s); "
            "ignoring it - reading the live list" % e)
        return False


_CAREER_FP = None   # (basePtr, fixture array, standings) of the last live load


def _cal_snap_reset():
    """Forget the stored calendar capture (a fresh cave after Attach:
    the old basePtr no longer means anything)."""
    _CAL_SNAP["base"] = 0
    _CAL_SNAP["count"] = 0
    _CAL_SNAP["indices"] = ()
    _CAL_SNAP["at"] = None
    _CAL_SNAP["logs"] = 0


def _cal_snap_update(read, cal_data_addr, log=None):
    """If the calendar cave holds a valid capture right now, copy it
    into _CAL_SNAP. The hook overwrites the cave on every call -
    empty calendar calls included - so a good capture can be gone a
    second later; the newest valid one is kept here. Returns True
    when a capture is held after this call."""
    try:
        base_ptr = _u64(read(cal_data_addr, 8))
        count = _u32(read(cal_data_addr + 8, 4))
        ser = _u64(read(cal_data_addr + (CAL_SER_OFF - CAL_DATA_OFF), 8))
    except GameError:
        return bool(_CAL_SNAP["count"])
    if base_ptr and count and not (count & 0x80000000) \
            and count <= CAL_MAX and _plausible_ptr(base_ptr):
        if base_ptr != _CAL_SNAP["base"] \
                or count != _CAL_SNAP["count"]:
            try:
                idx = struct.unpack("<%dI" % count,
                                    read(cal_data_addr + 12,
                                         count * 4))
            except GameError:
                return bool(_CAL_SNAP["count"])
            _CAL_SNAP["base"] = base_ptr
            _CAL_SNAP["count"] = count
            _CAL_SNAP["ser"] = ser
            _CAL_SNAP["indices"] = idx
            _CAL_SNAP["at"] = time.time()
            if log is not None and _CAL_SNAP["logs"] < 5:
                _CAL_SNAP["logs"] += 1
                log("calendar capture stored: %d fixtures at "
                    "basePtr=0x%X (kept safe from empty calendar "
                    "calls)" % (count, base_ptr))
    return bool(_CAL_SNAP["count"])


def _qwords(data, base, log, n=0x100):
    for o in range(0, min(n, len(data) - 31), 32):
        log("  +0x%03X: %016X %016X %016X %016X"
            % ((o,) + struct.unpack_from("<4Q", data, o)))


_PROG = {"cb": None, "pct": 0.0}

# Cooperative cancellation for long loads (set by the Cancel button and
# by closing the window) and the time limit for the slot-table search.
_CANCEL = threading.Event()
SLOT_SCAN_TIMEOUT = 120.0  # seconds; the slot search gives up after this


def _check_cancel():
    if _CANCEL.is_set():
        raise LoadCancelled("load cancelled")


def progress(pct, msg=""):
    """Report load progress (0-100). Monotonic; no-op without a callback.
    Also the cancellation checkpoint of every memory scan - a scan calls
    progress per chunk, so a cancel lands within one chunk."""
    _check_cancel()
    if pct < _PROG["pct"]:
        pct = _PROG["pct"]
    _PROG["pct"] = pct
    cb = _PROG["cb"]
    if cb:
        try:
            cb(pct, msg)
        except LoadCancelled:
            raise
        except Exception:
            pass


def iter_chunks(read, regions, log=None, size=0x400000):
    done = 0
    total = max(1, sum(s_ for (_b, s_) in regions))
    scanned = 0
    start_pct = _PROG["pct"]
    for (b, s) in regions:
        off = 0
        while off < s:
            want = min(size, s - off)
            try:
                yield b + off, read(b + off, want)
            except GameError:
                step = 0x10000
                for o2 in range(off, off + want, step):
                    try:
                        yield b + o2, read(b + o2, min(step, s - o2))
                    except GameError:
                        pass
            off += want
            done += want
            scanned += want
            # each memory scan fills at most 60% of what is left up to 88%
            progress(start_pct + (88.0 - start_pct) * 0.6 * scanned / total,
                     "scanning game memory")
            if log and done >= 0x40000000:
                log("  ...scanned another 1 GB")
                done = 0


def _fix_array_score(read, A, idxs):
    if not _plausible_ptr(A) or A & 3:
        return 0.0
    sample = idxs if len(idxs) <= 40 else idxs[::max(1, len(idxs) // 40)]
    if not sample:
        return 0.0
    good = bad = 0
    for i in sample:
        try:
            raw = read(A + i * FIX_REC_SIZE, FIX_REC_SIZE)
        except GameError:
            return 0.0
        d = _u32(raw, FIX_DATE_OFF)
        h = _u16(raw, FIX_HOMEIDX_OFF)
        a = _u16(raw, FIX_AWAYIDX_OFF)
        if _date_ok(d) and h != a and h < 1024 and a < 1024:
            good += 1
        else:
            bad += 1
            if bad > len(sample) // 10:
                return 0.0
    return good / float(len(sample))


def _team_ok(names):
    if names:
        return lambda v: v in names
    return lambda v: 0 < v < 0x100000


def _stand_ok(read, S, sidx, ok):
    if not _plausible_ptr(S) or S & 3 or not sidx:
        return False
    seen = {}
    try:
        for i in sidx[:60]:
            v = _u32(read(S + i * STAND_REC_SIZE + STAND_TEAMID_OFF, 4))
            if not ok(v) or seen.get(v, i) != i:
                return False
            seen[v] = i
    except GameError:
        return False
    return True


def _used_idx(read, A, idxs):
    h, a = set(), set()
    for i in idxs:
        try:
            raw = read(A + i * FIX_REC_SIZE, FIX_REC_SIZE)
        except GameError:
            continue
        h.add(_u16(raw, FIX_HOMEIDX_OFF))
        a.add(_u16(raw, FIX_AWAYIDX_OFF))
    return sorted(h | a)


def _find_standings_in(read, nodes, sidx, ok):
    for x, buf in nodes.items():
        for o in OFFS:
            if o + 8 > len(buf):
                break
            s = _u64(buf, o)
            if _stand_ok(read, s, sidx, ok):
                return x, o, s
    return None


def _bfs(read, root, idxs, names, log, budget=6000):
    ok = _team_ok(names)
    seen = {root}
    q = collections.deque([(root, 0)])
    nodes = {}
    fix = None
    reads = 0
    while q and reads < budget:
        x, dep = q.popleft()
        try:
            buf = read(x, 0x200)
        except GameError:
            continue
        reads += 1
        nodes[x] = buf
        if fix is None:
            for o in OFFS:
                v = _u64(buf, o)
                if _fix_array_score(read, v, idxs) >= 0.9:
                    fix = (x, o, v)
                    log("  structure walk: fixture array at 0x%X "
                        "(node 0x%X + 0x%X, depth %d)" % (v, x, o, dep))
                    break
        if dep < 3:
            for o in range(0, 0x200, 8):
                v = _u64(buf, o)
                if _plausible_ptr(v) and v not in seen:
                    seen.add(v)
                    q.append((v, dep + 1))
    log("  structure walk visited %d nodes" % len(nodes))
    if not fix:
        return None
    sidx = _used_idx(read, fix[2], idxs)
    st = _find_standings_in(read, nodes, sidx, ok)
    if not st:
        log("  structure walk: found fixtures but no standings list there")
        return fix[2], None
    log("  structure walk: standings at 0x%X (node 0x%X + 0x%X)"
        % (st[2], st[0], st[1]))
    return fix[2], st[2]


def _scan_dates(read, regions, log):
    dates = set()
    for addr, data in iter_chunks(read, regions, log):
        for m in _DATE_RE.finditer(data):
            p = m.start() - 2
            if p < 0 or p & 3 or addr & 3:
                continue
            if _date_ok(_u32(data, p)):
                dates.add(addr + p)
    log("  date scan: %d date-like values in memory" % len(dates))
    return dates


def _bases_by_indices(dates, idxs):
    i0 = idxs[0]
    others = idxs[1:6]
    out = []
    for a in dates:
        base = a - FIX_DATE_OFF - i0 * FIX_REC_SIZE
        if base <= 0x10000 or base & 3:
            continue
        if all(base + j * FIX_REC_SIZE + FIX_DATE_OFF in dates for j in others):
            out.append(base)
            if len(out) > 20000:
                break
    return out


def _bases_by_runs(dates, minrun=20):
    out = []
    for a in dates:
        if a - FIX_REC_SIZE in dates:
            continue
        n = 1
        while a + n * FIX_REC_SIZE in dates and n < 100000:
            n += 1
        if n >= minrun:
            out.append((a - FIX_DATE_OFF, n))
    return out


def _find_pointers(read, regions, targets, log):
    pats = {struct.pack("<Q", t): t for t in targets}
    hits = {t: [] for t in targets}
    for addr, data in iter_chunks(read, regions, log):
        for pat, t in pats.items():
            i = data.find(pat)
            while i >= 0:
                if not i & 7:
                    hits[t].append(addr + i)
                i = data.find(pat, i + 1)
    return hits


def _scan_standings_runs(read, regions, near, sidx, ok_ids, log):
    need = max(sidx) + 1 if sidx else 8
    need = min(need, 64)
    best = []
    sel = [(b, s) for (b, s) in regions if abs(b - near) < 0x10000000]
    log("  fallback: scanning %d regions near the fixtures for team-id runs"
        % len(sel))
    for addr, data in iter_chunks(read, sel, log):
        arr = array.array("I")
        arr.frombytes(data[:len(data) & ~3])
        n = len(arr)
        j = 0
        while j < n - 10 * 3:
            if arr[j] in ok_ids and arr[j + 10] in ok_ids and arr[j + 20] in ok_ids:
                ids = []
                k = 0
                while k < need and j + 10 * k < n and arr[j + 10 * k] in ok_ids:
                    ids.append(arr[j + 10 * k])
                    k += 1
                if k >= need and len(set(ids)) == len(ids):
                    best.append(addr + j * 4 - STAND_TEAMID_OFF)
                    j += 10 * need
                    continue
            j += 1
    best.sort(key=lambda a: abs(a - near))
    return best


def _ascii_frac(b):
    if not b:
        return 0.0
    return sum(1 for x in b if 0x20 <= x <= 0x7E or x in (9, 10, 13)) / float(len(b))


def _rec_ok(raw):
    """A plausible fixture record: valid date, plausible varying slot
    fields, and not a piece of ASCII/XML text."""
    if len(raw) < FIX_REC_SIZE or not _date_ok(_u32(raw, FIX_DATE_OFF)):
        return False
    h = _u16(raw, FIX_HOMEIDX_OFF)
    a = _u16(raw, FIX_AWAYIDX_OFF)
    if h == a or h >= 0x8000 or a >= 0x8000:
        return False
    # bytes outside the date dword: text records are mostly printable
    rest = raw[:FIX_DATE_OFF] + raw[FIX_DATE_OFF + 4:FIX_REC_SIZE]
    if _ascii_frac(rest) > 0.6:
        return False
    return True


def _rec_texty(raw):
    """A record whose date dword is valid but that is really a piece of an
    ASCII/XML text buffer (freed memory reused for text, e.g. bytes like
    'DES', 'tile', 'Insta', '<prop'): over half of its non-date bytes are
    printable and it holds a printable word. Such a record passes _rec_ok
    when the text happens to leave both slot fields small, so it needs this
    extra check."""
    rest = raw[:FIX_DATE_OFF] + raw[FIX_DATE_OFF + 4:FIX_REC_SIZE]
    if _ascii_frac(rest) <= 0.5:
        return False
    run = 0
    for x in rest:
        run = run + 1 if 0x20 <= x <= 0x7E else 0
        if run >= 4:
            return True
    return False


def _run_quality(read, b, n, log=None):
    """Score a run of dated records. 0 = reject. Higher = better."""
    step = max(1, n // 120)
    sample = []
    for i in range(0, n, step):
        try:
            sample.append(read(b + i * FIX_REC_SIZE, FIX_REC_SIZE))
        except GameError:
            pass
    if len(sample) < 6:
        return 0.0
    good = [r for r in sample if _rec_ok(r)]
    frac = len(good) / float(len(sample))
    if frac < 0.9:
        return 0.0
    slots = set()
    for r in good:
        slots.add(_u16(r, FIX_HOMEIDX_OFF))
        slots.add(_u16(r, FIX_AWAYIDX_OFF))
    if len(slots) < 4:
        return 0.0
    if len(set(_u32(r, FIX_DATE_OFF) for r in good)) < 2:
        return 0.0
    if _ascii_frac(b"".join(sample)) > 0.5:
        return 0.0
    # structure bytes: the real records keep the same flag bytes after the
    # slots (the log showed ff in the neighbours); text never does
    sc = frac + min(len(slots), 40) / 40.0
    ff = sum(1 for r in good if r[0x1B] in (0, 0xff) and r[0x1F] in (0, 0xff))
    sc += ff / float(len(good))
    # League-agnostic schedule structure. A real fixture list is a
    # round-robin: pairings come in both directions (home and away legs)
    # and every team slot is reused many times. Junk arrays with valid
    # dates (sim results, reused text buffers) fail this, with no team
    # or league knowledge needed - any career in any league scores the
    # same way.
    pairs = set()
    for r in good:
        pairs.add((_u16(r, FIX_HOMEIDX_OFF), _u16(r, FIX_AWAYIDX_OFF)))
    npr = sum(1 for (h, a) in pairs if h != a)
    if npr:
        recip = sum(1 for (h, a) in pairs if h != a and (a, h) in pairs)
        sc += recip / float(npr)
    reuse = len(good) / float(len(slots))
    sc += min(reuse, 8.0) / 8.0
    return sc


def _cache_ok(read, c, idxs, ok):
    fb, sb = c.get("fix"), c.get("stand")
    if not fb or _fix_array_score(read, fb, idxs) < 0.9:
        return None
    if sb and not _stand_ok(read, sb, _used_idx(read, fb, idxs), ok):
        sb = None
    return fb, sb


def discover_fixtures(read, regions, base_ptr, indices, names, log):
    """Find (fixture_base, standings_base, indices) without trusting the
    Cheat Table layout. Every step is logged."""
    ok = _team_ok(names)
    idxs = sorted(set(i for i in indices if 0 <= i < IDX_MAX))
    if len(idxs) != len(set(indices)):
        log("discovery: dropped %d junk calendar indices (>= %d)"
            % (len(set(indices)) - len(idxs), IDX_MAX))
    if _CACHE.get("fix") and _cache_fresh():
        if idxs:
            c = _cache_ok(read, _CACHE, idxs, ok)
            if c and c[1]:
                log("discovery: reusing the cached fixture array 0x%X, "
                    "standings 0x%X (still valid)" % c)
                return c[0], c[1], idxs
        else:
            c = _cache_ok_direct(read, _CACHE, ok)
            if c:
                log("discovery: reusing the cached fixture array 0x%X "
                    "(checked, still valid) - no memory scan needed" % c[0])
                return c
            log("discovery: the cached fixture list is stale (career "
                "reloaded?); scanning again")
    log("discovery: %d distinct captured fixture indices (min %s, max %s)"
        % (len(idxs), idxs[0] if idxs else "-", idxs[-1] if idxs else "-"))
    t0 = time.time()
    log("discovery step 1: walking pointers from the captured struct")
    r = _bfs(read, base_ptr, idxs, names, log) if idxs else None
    if r and r[1]:
        _CACHE.update(fix=r[0], stand=r[1])
        return r[0], r[1], idxs
    fbase = r[0] if r else None
    log("discovery step 1 took %.0f s" % (time.time() - t0))
    regs = list(regions) if regions else []
    if fbase is None and regs:
        log("discovery step 2: scanning game memory for the fixture records "
            "(about 20-60 seconds; the window stays alive and Cancel "
            "stops it)")
        dates = _scan_dates(read, regs, log)
        _RUNS[:] = _bases_by_runs(dates, 8)
        cands = _bases_by_indices(dates, idxs) if idxs else []
        scored = []
        for c in cands:
            s = _fix_array_score(read, c, idxs)
            if s >= 0.9:
                scored.append((s, c))
        scored.sort(reverse=True)
        log("  %d candidate fixture arrays match the captured indices"
            % len(scored))
        if scored:
            cl = [c for _s, c in scored][:12]
            ph = {}
            if len(cl) > 1:
                log("  several candidates (shifted copies fit equally well); "
                    "looking for the real one by its pointer...")
                ph = _find_pointers(read, regs, cl, log)
                withp = [c for c in cl if ph.get(c)]
                log("  candidates that something points to: %s"
                    % ", ".join("0x%X" % c for c in withp[:8]))
                cl = withp or cl
            fbase = cl[0]
            if len(cl) > 1:
                log("  WARNING: still ambiguous, using 0x%X (unverified)"
                    % fbase)
        else:
            runs = _bases_by_runs(dates)
            log("  no match with the indices. %d long runs of dated 0x28-byte "
                "records found; checking each one" % len(runs))
            ranked = []
            for (b, n) in runs:
                q = _run_quality(read, b, n)
                ranked.append((q, n, b))
            ranked.sort(reverse=True)
            for (q, n, b) in ranked[:14]:
                log("    run at 0x%X, %d records, quality %.2f%s"
                    % (b, n, q, "" if q else " REJECTED (text/junk)"))
            good_runs = [(q, n, b) for (q, n, b) in ranked if q > 0]
            _RUNS[:] = [(b, n) for (q, n, b) in good_runs]
            if good_runs:
                q, n, fbase = good_runs[0]
                idxs = list(range(n))
                _CACHE["nfix"] = n
                log("  using the best valid run 0x%X (%d records); the list "
                    "will show ALL its fixtures, not only the displayed "
                    "month" % (fbase, n))
    if fbase is None:
        return None
    log("discovery step 2 done at %.0f s" % (time.time() - t0))
    log("fixture array: 0x%X" % fbase)
    try:
        _qwords(read(fbase + idxs[0] * FIX_REC_SIZE, 0x50), 0, log, 0x40)
    except GameError:
        pass
    sidx = _used_idx(read, fbase, idxs)
    if regs:
        log("discovery step 3: looking for pointers to the fixture array")
        hits = _find_pointers(read, regs, [fbase], log)[fbase]
        log("  %d pointer(s) to it: %s" % (len(hits),
            ", ".join("0x%X" % h for h in hits[:8])))
        if fbase:
            _CACHE.update(fix=fbase, stand=None)
        for P in hits[:30]:
            _check_cancel()
            try:
                win = read(P - 0x200, 0x400)
            except GameError:
                continue
            for o in range(0, 0x400, 8):
                v = _u64(win, o)
                if not _plausible_ptr(v):
                    continue
                try:
                    buf = read(v, 0x100)
                except GameError:
                    continue
                for o2 in OFFS:
                    s = _u64(buf, o2)
                    if _stand_ok(read, s, sidx, ok):
                        log("  standings at 0x%X (via 0x%X + 0x%X)"
                            % (s, v, o2))
                        _CACHE.update(fix=fbase, stand=s)
                        return fbase, s, idxs
        log("  no standings list found near the pointers")
        ids = set(names) if names else set(range(1, 0x20000))
        runs = _scan_standings_runs(read, regs, fbase, sidx, ids, log)
        log("  fallback found %d possible standings arrays" % len(runs))
        for S in runs[:5]:
            log("    0x%X" % S)
        if runs:
            log("  using the closest one (HEURISTIC, check the team names!)")
            return fbase, runs[0], idxs
    log("discovery failed after %.0f s" % (time.time() - t0))
    return None



# ---------------------------------------------------------------------------
# Team id field calibration. The fixture record fields may be bit-packed
# team ids (like the game DB), not 16-bit standings indices. We search every
# bit offset for an 18-bit field whose values are real team ids.
# ---------------------------------------------------------------------------
def calibrate_team_fields(recs, names, log, depth=18):
    """recs: list of (date, raw_record_bytes). Returns (home_start, away_start,
    bias) or None.

    League-agnostic: the field PAIR is chosen by the schedule it
    produces. A correct pair maps almost every record to two different
    real teams and produces reciprocal pairings; a wrong pair (one that
    decodes to teams playing themselves) is rejected even when its
    individual fields score 100%."""
    if not recs:
        return None
    nonames = not names
    if nonames:
        log("calibration without team names: team ids cannot be verified; "
            "the fields are chosen by structure only and the result is "
            "UNVERIFIED - check the list before queueing anything")
    sample = recs if len(recs) <= 400 else recs[::len(recs) // 400]
    bigs = [int.from_bytes(r[1], "little") for r in sample]
    mask = (1 << depth) - 1
    nbits = FIX_REC_SIZE * 8
    if names:
        ok_id = lambda v: v in names
    else:
        ok_id = lambda v: 0 < v < 0x30000
    cands = []   # (frac, distinct, bias, start_bit)
    for bias in (0, 1):
        _check_cancel()
        for s in range(0, nbits - depth + 1):
            vals = [(b >> s) & mask for b in bigs]
            if len(set(vals)) < 3:
                continue
            good = [v + bias for v in vals if ok_id(v + bias)]
            frac = len(good) / float(len(vals))
            # zero-heavy regions spuriously score when 0 + bias is a real
            # team id; a real team field covers MANY distinct teams
            if frac >= 0.8 and len(set(good)) >= 8:
                cands.append((frac, len(set(good)), bias, s))
    if not cands and not nonames:
        # a mixed array (fixture records interleaved with other dated
        # records, seen after a crash) can put every bit field under the
        # 80% bar. Retry at 50%; the pair scoring below still applies. A
        # wrong mapping fails safe: the queued ids simply never match what
        # the game passes to the hook.
        for bias in (0, 1):
            for s in range(0, nbits - depth + 1):
                vals = [(b >> s) & mask for b in bigs]
                if len(set(vals)) < 3:
                    continue
                good_vals = [v + bias for v in vals if ok_id(v + bias)]
                frac = len(good_vals) / float(len(vals))
                if len(set(good_vals)) >= 8 and frac >= 0.5:
                    cands.append((frac, len(set(good_vals)), bias, s))
        if cands:
            log("calibration: no bit field reached 80%%; LENIENT 50%% pass "
                "found %d candidate field(s) - the team mapping is "
                "UNCERTAIN, check that the fixture list shows the right "
                "teams before queueing anything" % len(cands))
    cands.sort(key=lambda c: (-c[0], -c[1], c[3]))
    log("calibration: %d candidate bit fields (18-bit, values are real "
        "team ids)" % len(cands))
    for c in cands[:8]:
        log("  start bit %d (byte +0x%X bit %d) bias %d: %.0f%% valid, "
            "%d distinct teams"
            % (c[3], c[3] // 8, c[3] % 8, c[2], c[0] * 100, c[1]))
    if not cands:
        return None
    # score field PAIRS by the schedule they produce
    fields = cands[:24]
    pairs = []
    for i in range(len(fields)):
        for j in range(i + 1, len(fields)):
            f1, f2 = fields[i], fields[j]
            if f1[2] != f2[2] or abs(f1[3] - f2[3]) < depth:
                continue
            pairs.append((f1, f2))
    scored = []
    for (f1, f2) in pairs[:60]:
        bias = f1[2]
        s1, s2 = f1[3], f2[3]
        mapped = [(((b >> s1) & mask) + bias, ((b >> s2) & mask) + bias)
                  for b in bigs]
        selfp = sum(1 for (h, a) in mapped if h == a)
        valid = sum(1 for (h, a) in mapped if ok_id(h) and ok_id(a))
        pairset = set(mapped)
        npr = sum(1 for (h, a) in pairset if h != a)
        recip = sum(1 for (h, a) in pairset if h != a and (a, h) in pairset)
        sc = (valid / float(len(mapped))) + (recip / float(npr) if npr
                                             else 0.0) \
            - 2.0 * selfp / float(len(mapped))
        scored.append((sc, selfp, s1, s2, bias))
    scored.sort(key=lambda x: -x[0])
    if not scored:
        log("calibration failed: no usable field pair")
        return None
    sc, selfp, s1, s2, bias = scored[0]
    log("calibration: %d field pair(s) scored; best %.2f: start bits %d "
        "and %d, bias %d, self-plays %d/%d"
        % (len(scored), sc, s1, s2, bias, selfp, len(sample)))
    if selfp > max(2, 0.05 * len(sample)):
        log("calibration FAILED: every candidate field pair maps some "
            "matches as a team playing itself; this record run is "
            "probably not the real fixture list")
        return None
    home, away = sorted((s1, s2))
    log("calibration result: home field bit %d, away field bit %d, bias "
        "%d. NOTE: with no external ground truth the home/away order is "
        "a guess (lower bit = home); if the list shows home and away "
        "swapped for every match, just enter the score with the "
        "teams flipped in the score boxes." % (home, away, bias))
    return home, away, bias


def _structural_score(fixtures):
    """League-agnostic health score for a mapped fixture list
    [(date, home, away)]. Returns (score, stats).

    A real schedule has no self-plays, most pairings in both directions
    (home and away legs) and many distinct opponents per team. No team
    or league knowledge needed: a wrong record run or a wrong mapping
    (teams playing themselves, random pairings) scores low in any
    career."""
    n = len(fixtures)
    if not n:
        return 0.0, {"n": 0, "selfplay": 0, "recip": 0.0, "opp_med": 0,
                     "teams": 0}
    selfp = sum(1 for (_d, h, a) in fixtures if h == a)
    pairset = set((h, a) for (_d, h, a) in fixtures)
    npr = sum(1 for (h, a) in pairset if h != a)
    recip = sum(1 for (h, a) in pairset if h != a and (a, h) in pairset)
    opp = {}
    for (_d, h, a) in fixtures:
        if h == a:
            continue
        opp.setdefault(h, set()).add(a)
        opp.setdefault(a, set()).add(h)
    oppc = sorted(len(v) for v in opp.values())
    opp_med = oppc[len(oppc) // 2] if oppc else 0
    recip_frac = recip / float(npr) if npr else 0.0
    score = recip_frac + min(opp_med, 12) / 12.0 - 2.0 * selfp / float(n)
    return score, {"n": n, "selfplay": selfp, "recip": recip_frac,
                   "opp_med": opp_med, "teams": len(opp)}


def validate_structure(fixtures, log, names=None, n_main=0):
    """League-agnostic validation report. Logs the shape of the
    mapped list and returns (score, stats)."""
    names = names or {}
    main = fixtures[:n_main] if n_main else fixtures
    score, st = _structural_score(main)
    log("structure check: %d matches, %d distinct teams, %d self-plays, "
        "%.0f%% of pairings also have the reverse fixture, median %d "
        "distinct opponents per team (score %.2f)"
        % (st["n"], st["teams"], st["selfplay"], 100 * st["recip"],
           st["opp_med"], score))
    apps = collections.Counter()
    for (_d, h, a) in fixtures:
        if h == a:
            continue
        apps[h] += 1
        apps[a] += 1
    log("most-active teams: %s"
        % ", ".join("%s (%d)" % (names.get(t, str(t)), c)
                    for t, c in apps.most_common(8)))
    months = collections.Counter(d // 100 for d, _h, _a in fixtures)
    log("fixtures per month: %s" % sorted(months.items()))
    if st["selfplay"] or (st["n"] >= 60 and st["recip"] < 0.08
                          and st["opp_med"] < 4):
        log("WARNING: this does NOT look like a real fixture list "
            "(self-plays or no reciprocal pairings) - the record run or "
            "the team mapping is probably wrong. Do not queue fixes from "
            "it; send the log.")
    return score, st


# ---------------------------------------------------------------------------
# The fixture record fields at +0x1A / +0x1E are slot numbers (in one
# observed La Liga career: 0xFB6..0xFC9 for the 20 league teams, 0x3A2..0x3A5
# for a group of 4; other careers use other ranges). We locate the table the
# slots index into: entries at a fixed stride whose dword, 18-bit masked and
# plus a small delta (0 or 1), is a real team id.
#
# The solve is league-agnostic: the schedule itself is the pattern. A real
# table must map EVERY slot the fixtures use to a real, distinct team id,
# and the minimum used slot pins the table base, so no team needs to be
# known in advance.
# ---------------------------------------------------------------------------
_SLOTNORM = {"mask": 0xFFFFFFFF, "delta": 0}


def _norm(v):
    return (v & _SLOTNORM["mask"]) + _SLOTNORM["delta"]


def solve_standings(read, regions, recs, names, log, fix_base=None,
                    anchors=None, timeout=SLOT_SCAN_TIMEOUT):
    """Find F, stride such that team(slot) = (dword at F + slot*stride,
    18-bit masked) + delta. Returns (F, stride) or None.

    anchors: {slot: team_id} identity constraints recovered from the
    standings list (the records it mapped to real teams). A pure scan is
    shift-ambiguous inside one dense league block - a base shifted by k
    slots also maps every used slot to a real, distinct team - so
    without anchors the best candidate is picked by validity and league
    purity and the result is logged as UNCERTAIN; with anchors every
    anchor slot must map to its exact team, which pins the base.

    The scan is bounded and cancellable. The unbounded costs are closed:
    - anchors outside the main run's slots are ignored (they could never
      be confirmed, so NO table could pass and the scan never stopped
      early);
    - two anchor slots prefilter each candidate for two lookups before
      the loose check and the verify step (verify costs one small memory
      read per used slot - a storm of those reads is the slow part);
    - the verify step itself is capped (MAX_VERIFY);
    - every chunk reports progress and checks the Cancel flag, a
      heartbeat line is logged every few seconds, and the whole search
    gives up with a clear log line after `timeout` seconds
    (None = no limit), letting the loader fall back to calibration."""
    if not names:
        log("slot search needs the team names (they are not loaded)")
        return None
    t0 = time.time()
    deadline = None if timeout is None else t0 + timeout
    anchors = anchors or {}
    used = set()
    for (_d, raw) in recs:
        for o in (FIX_HOMEIDX_OFF, FIX_AWAYIDX_OFF):
            v = _u16(raw, o)
            if v < 0x7000:
                used.add(v)
    U = sorted(used)
    log("slot search: %d distinct slots used by the fixtures (min %s, "
        "max %s); %d identity anchor(s) from the standings list"
        % (len(U), U[0] if U else "-", U[-1] if U else "-", len(anchors)))
    if len(U) < 6:
        log("slot search: too few distinct slots; giving up")
        return None
    if anchors:
        # The anchors come from ALL the record runs (cups too), but the
        # verify step only maps the slots of the main run. An anchor
        # outside those slots can never be confirmed, and with even one
        # such anchor NO table could ever pass, so those anchors are
        # dropped before the scan.
        in_u = {u: a for u, a in anchors.items() if u in used}
        if len(in_u) != len(anchors):
            log("slot search: %d anchor(s) sit outside the slots of the "
                "main run and could never be confirmed; ignoring them"
                % (len(anchors) - len(in_u)))
            anchors = in_u
    # stored values are (id - delta) & 0x3FFFF, delta in {0, 1}
    tab18 = bytearray(1 << 18)
    for i in names:
        tab18[i & 0x3FFFF] = 1
        tab18[(i - 1) & 0x3FFFF] = 1
    u0 = U[0]
    rest = sorted(U[1:])
    strict = rest[:4]
    step = max(1, len(rest[4:]) // 36)
    loose = rest[4:][::step][:36]
    strides = list(range(0x14, 0x61, 4)) + list(range(0x68, 0x101, 8))
    regs = list(regions)
    if fix_base is not None:
        near = [r for r in regs if abs(r[0] - fix_base) < 0x10000000
                or r[0] <= fix_base < r[0] + r[1]]
        far = [r for r in regs if r not in near]
        passes = [("near the fixtures", near, strides),
                  ("all memory", far, (0x28, 0x2C, 0x30, 0x34, 0x38, 0x40))]
    else:
        passes = [("all memory", regs, strides)]

    def verify(F, stride):
        """Map every used slot through (F, stride). Returns
        (delta, anchor_hits, valid_frac, distinct_frac, ids) or None."""
        vals = {}
        try:
            for u in U:
                vals[u] = _u32(read(F + u * stride, 4)) & 0x3FFFF
        except GameError:
            return None
        best = None
        for delta in (0, 1):
            ids = {u: v + delta for u, v in vals.items()}
            good = [v for v in ids.values() if v in names]
            frac = len(good) / float(len(ids))
            dist = len(set(good)) / float(max(1, len(good)))
            aok = sum(1 for u, want in anchors.items()
                      if ids.get(u) == want)
            if best is None or (aok, frac, dist) > best[1:4]:
                best = (delta, aok, frac, dist, ids)
        if anchors and best[1] < len(anchors):
            return None
        if best[2] >= 0.9 and best[3] >= 0.9:
            return best
        return None

    import array as _array
    cands = []
    tried = 0
    verified = 0
    MAX_VERIFY = 400   # cap on the slow confirm step; plenty in practice
    verify_capped = False
    # With anchors, two of them are a near-free prefilter - a real
    # table must store exactly (anchor id - delta) & 0x3FFFF at the
    # anchor slot, so a candidate failing that in-chunk never reaches
    # the loose check or the 84-reads-per-candidate verify step.
    anch_pref = sorted(anchors.items())[:2]
    timed_out = False
    heart = t0
    pstart = _PROG["pct"]
    grand = max(1, sum(s_ for (_l, r_, _s) in passes for (_b, s_) in r_))
    scanned_all = 0
    for (label, rg, strs) in passes:
        if cands and (anchors or len(cands) >= 40):
            break
        # per-stride strict slot pattern, computed ONCE per pass
        pat = []
        for stride in strs:
            offs4 = [((u - u0) * stride) // 4 for u in strict]
            span4 = (strict[-1] - u0) * (stride // 4) if strict else 0
            pat.append((stride, offs4, span4))
        log("  scanning %s (%d region(s), %d stride(s)); the schedule "
            "itself is the pattern (%.0f s)"
            % (label, len(rg), len(strs), time.time() - t0))
        for (b, sz) in rg:
            if cands and (anchors or len(cands) >= 40):
                break
            off = 0
            overlap = 0x2000
            while off < sz and not (anchors and cands):
                _check_cancel()
                if deadline is not None and time.time() > deadline:
                    timed_out = True
                    break
                want = min(0x400000, sz - off)
                try:
                    data = read(b + off, want)
                except GameError:
                    off += want
                    scanned_all += want
                    continue
                arr = _array.array("I")
                arr.frombytes(data[:len(data) & ~3])
                n = len(arr)
                hits = [i for i in range(n) if tab18[arr[i] & 0x3FFFF]]
                inner = 0
                for stride, offs4, span4 in pat:
                    if cands and anchors:
                        break
                    for i in hits:
                        inner += 1
                        if inner & 0x1FFF == 0:
                            # even inside one heavy chunk the search
                            # stays cancellable and time-bounded
                            _check_cancel()
                            if deadline is not None \
                                    and time.time() > deadline:
                                timed_out = True
                                break
                        if i + span4 >= n:
                            continue
                        ok = True
                        for o4 in offs4:
                            if not tab18[arr[i + o4] & 0x3FFFF]:
                                ok = False
                                break
                        if not ok:
                            continue
                        if anch_pref:
                            # two anchor slots decide almost every
                            # candidate for two lookups, before the loose
                            # check and the 84-reads-per-candidate verify
                            # step
                            aok = True
                            for au, aid in anch_pref:
                                aj = i + ((au - u0) * stride) // 4
                                if aj >= n:
                                    continue  # not in this chunk; the
                                    # verify step checks it
                                av = arr[aj] & 0x3FFFF
                                if av != (aid & 0x3FFFF) and \
                                        av != ((aid - 1) & 0x3FFFF):
                                    aok = False
                                    break
                            if not aok:
                                continue
                        j_ok = 0
                        j_n = 0
                        for u in loose:
                            j = i + ((u - u0) * stride) // 4
                            if j >= n:
                                continue
                            j_n += 1
                            if tab18[arr[j] & 0x3FFFF]:
                                j_ok += 1
                        if j_n and j_ok < 0.9 * j_n:
                            continue
                        F = b + off + 4 * i - u0 * stride
                        if F <= 0 or F & 3:
                            continue
                        tried += 1
                        if verified >= MAX_VERIFY:
                            if not verify_capped:
                                verify_capped = True
                                log("  slot search: %d confirmations "
                                    "done, capping the slow verify "
                                    "step (%.0f s)"
                                    % (MAX_VERIFY, time.time() - t0))
                            continue
                        verified += 1
                        v = verify(F, stride)
                        if v:
                            cands.append((v[2], v[3], F, stride,
                                          v[0], v[4]))
                            if anchors:
                                break
                    if timed_out:
                        break
                off += want - overlap if want > overlap else want
                scanned_all += want
                progress(pstart + (96.0 - pstart) * scanned_all / grand,
                         "slot search %s: %d/%d MB, %d candidate(s), "
                         "%.0f s" % (label, scanned_all // 0x100000,
                                     grand // 0x100000, len(cands),
                                     time.time() - t0))
                if time.time() - heart > 8:
                    heart = time.time()
                    log("  slot search still working: %d/%d MB of the %s "
                        "pass, %d candidate base(s) tried, %.0f s"
                        % (scanned_all // 0x100000, grand // 0x100000,
                           label, tried, time.time() - t0))
            if timed_out:
                break
        if timed_out:
            break
    if not cands:
        if timed_out:
            log("slot search GAVE UP after %.0f s (time limit %.0f s): "
                "scanned %d of %d MB, %d candidate table base(s) tried, "
                "none confirmed. The fixtures could not be mapped to "
                "teams this time; trying the bit-field calibration "
                "fallback now. Clicking Load fixtures again retries from "
                "scratch."
                % (time.time() - t0, timeout,
                   scanned_all // 0x100000, grand // 0x100000, tried))
        else:
            log("slot search FAILED after %.0f s (%d candidate table "
                "base(s) tried, none mapped every used slot to real "
                "distinct teams)"
                % (time.time() - t0, tried))
        return None
    if timed_out:
        log("slot search hit the %.0f s time limit but already holds %d "
            "candidate table base(s); using the best of them"
            % (timeout, len(cands)))
    cands.sort(key=lambda c: (-c[0], -c[1]))
    top = [c for c in cands if (c[0], c[1]) == (cands[0][0], cands[0][1])]
    pick = top[0]
    if len(top) > 1 and not anchors:
        # shift-ambiguous: the mapped team sets are bijections of each
        # other, so schedule structure cannot tell them apart; real-world
        # league purity (which of the mapped teams actually play in one
        # league) is the only offline signal left.
        def purity(c):
            tn = [names[i] for i in c[5].values() if i in names]
            return _league_hits(tn)
        top.sort(key=lambda c: -purity(c))
        pick = top[0]
        log("slot search: %d equally valid table bases (shift ambiguity "
            "inside one league block); picked the one whose teams best "
            "match a real league (%d/%d keyword hits). The mapping is "
            "UNCERTAIN - check the team names in the list before "
            "queueing anything"
            % (len(top), purity(pick), len(U)))
    frac, dist, F, stride, delta, ids = pick
    _SLOTNORM["mask"] = 0x3FFFF
    _SLOTNORM["delta"] = delta
    log("slot table found: team of slot s = (dword at 0x%X + s*0x%X & "
        "0x3FFFF) + %d  (%.0f%% of the used slots are real teams, %.0f%% "
        "distinct, %.0f s)"
        % (F, stride, delta, frac * 100, dist * 100, time.time() - t0))
    return F, stride


# ---------------------------------------------------------------------------
# Hook-template fixture learning. The match hook's diagnostics ring
# tells Python which team ids every simulated match had, and the diag
# header stores r13, the match record pointer. A capture is a validated
# copy of the memory around that record; from captures the tool learns
# the record's date field and finds every record of the same shape.
# ---------------------------------------------------------------------------
def _read_window(read, addr, size):
    """read [addr, addr+size). Tries one read; if that fails or is
    short (ReadProcessMemory is all-or-nothing across an unmapped page),
    reads page by page and zero-fills what is unreadable. Returns
    (bytes, [(start, end) unreadable ranges relative to addr], error)."""
    err = ""
    try:
        w = read(addr, size)
        if len(w) >= size:
            return w[:size], [], ""
        err = "short read (%d of %d bytes)" % (len(w), size)
    except GameError as e:
        err = str(e)
    out = bytearray(size)
    bad = []
    pos = 0
    while pos < size:
        n = min(0x1000 - ((addr + pos) & 0xFFF), size - pos)
        try:
            c = read(addr + pos, n)
            if len(c) < n:
                raise GameError("short")
            out[pos:pos + n] = c
        except GameError:
            if bad and bad[-1][1] == pos:
                bad[-1] = (bad[-1][0], pos + n)
            else:
                bad.append((pos, pos + n))
        pos += n
    return bytes(out), bad, err


def _capture_try(read, last_r13, ring_home, ring_away, ring_pre,
                 ring_post):
    """like _capture_from_diag but returns (capture or None, reason)
    where reason is a diagnostic string (pointer, read error, the values
    found versus the ring values) for the log."""
    if not _plausible_ptr(last_r13):
        return None, "record pointer 0x%X is not plausible" % (last_r13 or 0)
    if not ring_home or not ring_away:
        return None, "ring entry has team id 0 (home=%d away=%d)" % (
            ring_home, ring_away)
    win, bad, err = _read_window(read, last_r13 - CAP_BACK,
                                 CAP_BACK + CAP_FWD)
    b = CAP_BACK
    if len(win) < CAP_BACK + CAP_FWD:
        return None, "window read returned %d bytes: %s" % (len(win), err)
    need = (b + 0x130, b + 0x140)
    if any(lo < need[1] and hi > need[0] for lo, hi in bad):
        return None, ("record unreadable at 0x%X (%s); unreadable ranges "
                      "(offsets from 0x%X): %s"
                      % (last_r13, err or "read failed",
                         last_r13 - CAP_BACK,
                         ", ".join("+0x%X..+0x%X" % x for x in bad[:6])))
    h, a_ = _u32(win, b + 0x134), _u32(win, b + 0x138)
    pre, post = _u32(win, b + 0x130), _u32(win, b + 0x13c)
    if h != ring_home or a_ != ring_away:
        hits = [o - b for o in range(0, len(win) - 4, 4)
                if _u32(win, o) == ring_home][:6]
        return None, ("ids at +0x134/+0x138 are %d/%d but the hook saw "
                      "%d/%d (record reused or freed since the hook call); "
                      "pre/post now 0x%08X/0x%08X, hook saw "
                      "0x%08X/0x%08X; home id %d found at r13 offsets: %s"
                      % (h, a_, ring_home, ring_away, pre, post, ring_pre,
                         ring_post, ring_home,
                         ", ".join("%+#x" % o for o in hits) or "none"))
    fresh = (pre == ring_pre and post == ring_post)
    note = ""
    if bad:
        note = " (partial window: %d unreadable range(s), zero-filled)" \
            % len(bad)
    return ({"r13": last_r13, "home": ring_home, "away": ring_away,
             "win": win, "fresh": fresh, "note": note,
             "pre_post": (pre, post, ring_pre, ring_post)}, "")


def _capture_from_diag(read, last_r13, ring_home, ring_away, ring_pre,
                       ring_post, log):
    """Read and validate the window around the hook's last match record.
    Returns a capture dict or None (see _capture_try for the reason)."""
    c, _why = _capture_try(read, last_r13, ring_home, ring_away, ring_pre,
                           ring_post)
    return c


def _date_offsets_in(win):
    """Offsets (relative to r13) of every valid date dword in the
    capture window."""
    out = []
    for o in range(0, len(win) - 4, 4):
        if _date_ok(_u32(win, o)):
            out.append(o - CAP_BACK)
    return out


def _captures_date_offsets(caps):
    """Date-field candidates: offsets holding a valid date in EVERY
    capture."""
    offs = None
    for c in caps:
        o = set(_date_offsets_in(c["win"]))
        offs = o if offs is None else (offs & o)
    return sorted(offs or [])


def _const_qwords(caps):
    """Qword offsets (relative to r13) identical across all captures -
    type markers/vtable pointers of the record, useful diagnostics."""
    if len(caps) < 2:
        return []
    w0 = caps[0]["win"]
    out = []
    for o in range(0, len(w0) - 8, 8):
        v = _u64(w0, o)
        if v and all(_u64(c["win"], o) == v for c in caps[1:]):
            out.append((o - CAP_BACK, v))
    return out


def _probe_stride(read, r13, stride, names):
    """Count the neighbours of the captured record at +/- k*stride whose
    team fields are two different real team ids. 0 = not an array of
    match records with this stride."""
    ok = _team_ok(names)
    good = 0
    for k in (1, -1, 2, -2, 3, -3):
        try:
            raw = read(r13 + k * stride + 0x134, 8)
        except GameError:
            return 0
        h, a = _u32(raw, 0), _u32(raw, 4)
        if h == a or not ok(h) or not ok(a):
            return 0
        good += 1
    return good


def _pick_date_offset(read, r13, stride, candidates, log):
    """Choose the date field among the candidates: the offset that holds
    a valid date along the record array (ties: the offset closest to
    r13, whose own fields are the likeliest)."""
    best = None
    for od in candidates:
        good = tot = 0
        for k in range(-6, 7):
            pos = r13 + k * stride + od
            if pos < 0x10000:
                continue
            try:
                d = _u32(read(pos, 4))
            except GameError:
                continue
            tot += 1
            if _date_ok(d):
                good += 1
        if tot and (best is None
                    or (good, -abs(od)) > (best[0], -abs(best[1]))):
            best = (good, od, tot)
    if best and best[0] >= max(3, 0.6 * best[2]):
        if len(candidates) > 1:
            log("hook-template: date field +0x%X (valid on %d/%d array "
                "records); other candidate(s) %s were ambiguous - if the "
                "dates look one match off, send the log"
                % (best[1], best[0], best[2],
                   ", ".join("+0x%X" % o for o in candidates
                             if o != best[1])))
        return best[1]
    return None


def _walk_array(read, r13, stride, names, date_off, log, limit=6000):
    """Walk the contiguous match-record array around the captured record
    to both ends. Returns [(date, home_id, away_id)] (date 0 when no
    date field is known)."""
    ok = _team_ok(names)

    def rec(pos):
        try:
            raw = read(pos + 0x134, 8)
        except GameError:
            return None
        h, a = _u32(raw, 0), _u32(raw, 4)
        if h == a or not ok(h) or not ok(a):
            return None
        d = 0
        if date_off is not None:
            try:
                d = _u32(read(pos + date_off, 4))
            except GameError:
                return None
            if not _date_ok(d):
                return None
        return (d, h, a)

    first = rec(r13)
    if first is None:
        return []
    out = [first]
    pos = r13
    for _i in range(limit):
        pos -= stride
        if pos < 0x10000:
            break
        r = rec(pos)
        if r is None:
            break
        out.append(r)
    pos = r13
    for _i in range(limit):
        pos += stride
        r = rec(pos)
        if r is None:
            break
        out.append(r)
    return out


def _scan_template(read, regions, date_offs, names, log,
                   timeout=TMPL_SCAN_TIMEOUT):
    """Find every memory record whose date field (at one of the learned
    offsets relative to the record's r13) is a valid date and whose team
    fields (+0x134/+0x138) hold two different real team ids. The scan is
    date-anchored (date-like dwords are rare), cancellable and
    time-limited. Returns {date_off: {record_pos: (date, home, away)}} -
    per candidate offset, because an aliased candidate (a neighbour
    record's date) must not mix its dates into the real records."""
    ok_ids = set(names) if names else None
    t0 = time.time()
    deadline = t0 + timeout
    found = {od: {} for od in date_offs}
    start_pct = _PROG["pct"]
    grand = max(1, sum(s for (_b, s) in regions))
    done = 0
    heart = t0
    timed_out = False
    nfound = 0
    for (b, s) in regions:
        off = 0
        overlap = 0x1000
        while off < s:
            _check_cancel()
            if time.time() > deadline:
                timed_out = True
                break
            want = min(0x400000, s - off)
            try:
                data = read(b + off, want)
            except GameError:
                off += want
                done += want
                continue
            base = b + off
            for m in _DATE_RE.finditer(data):
                p = m.start() - 2
                if p < 0 or p & 3 or base & 3:
                    continue
                d = _u32(data, p)
                if not _date_ok(d):
                    continue
                for od in date_offs:
                    hp = p - od + 0x134
                    if hp < 0 or hp + 8 > len(data):
                        continue
                    h = _u32(data, hp)
                    a = _u32(data, hp + 4)
                    if h == a or h == 0 or a == 0:
                        continue
                    if ok_ids is not None and (h not in ok_ids
                                               or a not in ok_ids):
                        continue
                    found[od][base + p - od] = (d, h, a)
                    nfound += 1
            off += want - overlap if want > overlap else want
            done += want
            progress(start_pct + (96.0 - start_pct) * done / grand,
                     "hook-template scan: %d/%d MB, %d record(s), %.0f s"
                     % (done // 0x100000, grand // 0x100000, nfound,
                        time.time() - t0))
            if time.time() - heart > 8:
                heart = time.time()
                log("  hook-template scan still working: %d/%d MB, %d "
                    "record(s), %.0f s"
                    % (done // 0x100000, grand // 0x100000, nfound,
                       time.time() - t0))
        if timed_out:
            break
    if timed_out:
        log("  hook-template scan GAVE UP after %.0f s (time limit %.0f "
            "s): scanned %d of %d MB, %d record(s) so far; using what it "
            "has" % (time.time() - t0, timeout, done // 0x100000,
                     grand // 0x100000, nfound))
    return found


# ---------------------------------------------------------------------------
# persist and reuse the learned match-record layout
# ---------------------------------------------------------------------------
def _layout_path():
    import os
    return os.path.join(_app_dir(), "matchfixer_layout.json")


def _layout_invalidate(log):
    """The saved layout file is not used anymore; move it aside so it
    is never read again."""
    import os
    p = _layout_path()
    if not os.path.exists(p):
        return
    try:
        os.replace(p, p.replace(".json", ".invalid.json"))
        log("saved layout: matchfixer_layout.json is from an older "
            "version and is not used; renamed to "
            "matchfixer_layout.invalid.json")
    except Exception as e:
        log("saved layout: could not rename matchfixer_layout.json (%s); "
            "it is ignored anyway" % e)


def _layout_valid(c):
    """Strict shape check of a layout dict (also run on files we wrote,
    so a hand-edited or corrupt file cannot drive the scanner)."""
    try:
        if not isinstance(c, dict) or c.get("format") != LAYOUT_FORMAT:
            return False
        od = c.get("date_off")
        if not isinstance(od, int) or isinstance(od, bool):
            return False
        if od % 4 or not -CAP_BACK <= od <= CAP_FWD - 4:
            return False
        st = c.get("stride")
        if not isinstance(st, int) or isinstance(st, bool):
            return False
        if st != 0 and (st % 4 or not 0x140 <= st <= 0x400):
            return False
        if c.get("home_off") != 0x134 or c.get("away_off") != 0x138:
            return False
        mk = c.get("markers", [])
        if not isinstance(mk, list) or len(mk) > 32:
            return False
        for m in mk:
            if (not isinstance(m, dict) or not isinstance(m.get("off"), int)
                    or m["off"] % 8 or not -CAP_BACK <= m["off"] < CAP_FWD
                    or not (isinstance(m.get("val"), int)
                            or isinstance(m.get("rva"), int))):
                return False
        return True
    except Exception:
        return False


def _layout_load(log):
    import json
    import os
    p = _layout_path()
    if not os.path.exists(p):
        return None
    try:
        with open(p, "r", encoding="utf-8") as f:
            c = json.load(f)
    except Exception as e:
        log("saved layout: could not read matchfixer_layout.json (%s); "
            "ignoring it" % e)
        return None
    if not _layout_valid(c):
        log("saved layout: matchfixer_layout.json has an unknown format "
            "or invalid fields; ignoring it (a sim-one-match run will "
            "write a new one)")
        return None
    if c.get("exe_size") and _EXE["size"] and c["exe_size"] != _EXE["size"]:
        log("saved layout: it was learned with a different game exe "
            "(size %s, now %s); ignoring it" % (c["exe_size"], _EXE["size"]))
        return None
    return c


def _layout_save(date_off, stride, caps, n_fix, log):
    """Write the learned layout (never addresses). Atomic replace."""
    import json
    import os
    import datetime
    if date_off is None:
        return
    markers = []
    if len(caps) >= 2:
        eb, es = _EXE["base"], _EXE["size"]
        for o, v in _const_qwords(caps)[:24]:
            if o % 8 or not 0 <= o < 0x130:
                continue   # only inside the record itself
            if eb and eb <= v < eb + es:
                markers.append({"off": o, "rva": v - eb})
            else:
                markers.append({"off": o, "val": v})
    c = {"format": LAYOUT_FORMAT, "tool": "v27",
         "saved": datetime.datetime.now().isoformat(timespec="seconds"),
         "date_off": int(date_off), "stride": int(stride or 0),
         "home_off": 0x134, "away_off": 0x138,
         "markers": markers, "exe_size": _EXE["size"] or None,
         "n_captures": len(caps), "n_fixtures_seen": int(n_fix)}
    if not _layout_valid(c):
        log("saved layout: not saved (layout failed its own check)")
        return
    p = _layout_path()
    try:
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump(c, f, indent=1)
        os.replace(p + ".tmp", p)
        log("saved layout: wrote matchfixer_layout.json (date field "
            "+0x%X, stride 0x%X, %d marker qword(s)); next time Load "
            "fixtures can work without simming a match"
            % (date_off, stride or 0, len(markers)))
    except Exception as e:
        log("saved layout: could not write matchfixer_layout.json: %s" % e)


def _days(d):
    import datetime
    try:
        return datetime.date(d // 10000, (d // 100) % 100, d % 100).toordinal()
    except ValueError:
        return None


def _validate_saved_result(recs, stride, log):
    """recs: {record_pos: (date, home, away)} from the saved-layout scan.
    Returns True only when the result looks like a real fixture list."""
    n = len(recs)
    if n < 60:
        log("saved layout: rejected, only %d record(s) found (need 60+)" % n)
        return False
    fx = sorted(set(recs.values()))
    sc, st = _structural_score(fx)
    if st["selfplay"] > max(2, 0.05 * st["n"]):
        log("saved layout: rejected, %d records have a team playing itself"
            % st["selfplay"])
        return False
    if st["teams"] < 4:
        log("saved layout: rejected, only %d distinct team(s)" % st["teams"])
        return False
    if st["n"] >= 100 and st["recip"] < 0.08 and st["opp_med"] < 4:
        log("saved layout: rejected, the pairings do not look like a "
            "schedule (reverse-fixture share %.0f%%, median %d opponents)"
            % (100 * st["recip"], st["opp_med"]))
        return False
    ds = sorted(x for x in (_days(d) for (d, _h, _a) in fx) if x)
    if not ds:
        log("saved layout: rejected, no valid dates")
        return False
    med = ds[len(ds) // 2]
    near = sum(1 for x in ds if abs(x - med) <= 1100)
    if near < 0.9 * len(ds):
        log("saved layout: rejected, dates are spread over too many "
            "years (%d of %d within 3 years of the median)"
            % (near, len(ds)))
        return False
    if stride:
        pos = set(recs)
        chained = sum(1 for p in pos if (p + stride) in pos
                      or (p - stride) in pos)
        if chained < 0.5 * n:
            log("saved layout: rejected, only %d of %d records sit at the "
                "saved stride 0x%X from another record"
                % (chained, n, stride))
            return False
    return True


def _fixtures_saved_layout(read, regions, names, log, t_start):
    """Find the fixture records by SHAPE using the layout saved by an
    earlier run. Returns [(date, home, away)] sorted, or None (reject /
    nothing found); the caller then falls back to the hook flow."""
    lay = _layout_load(log)
    if not lay:
        log("saved layout: none usable on disk yet")
        return None
    od, stride = lay["date_off"], lay["stride"]
    log("saved layout: found matchfixer_layout.json (date field +0x%X, "
        "stride 0x%X, saved %s); scanning memory by shape, no match sim "
        "needed" % (od, stride, lay.get("saved", "?")))
    found = _scan_template(read, regions, [od], names, log)
    recs = dict(found.get(od, {}))
    log("saved layout: the scan found %d candidate record(s)" % len(recs))
    if not recs:
        log("saved layout: nothing matched; falling back to the "
            "sim-one-match flow")
        return None
    eb, es = _EXE["base"], _EXE["size"]
    want = []
    for m in lay.get("markers", []):
        if "rva" in m:
            if eb:
                want.append((m["off"], eb + m["rva"]))
        else:
            want.append((m["off"], m["val"]))
    if want:
        keep = {}
        for pos, v in recs.items():
            _check_cancel()
            ok_all = True
            for o, val in want[:8]:
                try:
                    if _u64(read(pos + o, 8)) != val:
                        ok_all = False
                        break
                except GameError:
                    ok_all = False
                    break
            if ok_all:
                keep[pos] = v
        rate = len(keep) / float(len(recs))
        if rate >= 0.9:
            log("saved layout: %d of %d records carry the saved marker "
                "qwords; dropping the %d that do not"
                % (len(keep), len(recs), len(recs) - len(keep)))
            recs = keep
        else:
            log("saved layout: the saved marker qwords match %.0f%% of "
                "the records; too few to trust (they may change per run), "
                "so markers are not used to filter - shape + validation "
                "only" % (100 * rate))
    if not _validate_saved_result(recs, stride, log):
        log("saved layout: falling back to the sim-one-match flow (sim "
            "one match with Attach & Hook on, then Load fixtures)")
        return None
    out = sorted(set(recs.values()))
    sc, st = _structural_score(out)
    log("saved layout: ACCEPTED %d fixtures, %d distinct teams, %d "
        "self-plays, score %.2f (%.0f s). Check the list; if it looks "
        "wrong, sim one match and Load fixtures again, then send the log"
        % (st["n"], st["teams"], st["selfplay"], sc,
           time.time() - t_start))
    _CACHE["tmpl"] = {"date_off": od, "stride": stride}
    return out


def capture_today():
    """The current in-game date as the match hook saw it: the date field
    of the newest captured match record (a match sims on its date).
    None when nothing usable was captured or no date field is known."""
    od = (_CACHE.get("tmpl") or {}).get("date_off")
    if od is None or not _CAPTURES:
        return None
    c = _CAPTURES[-1]
    try:
        d = _u32(c["win"], CAP_BACK + od)
    except Exception:
        return None
    return d if _date_ok(d) else None


def _fixtures_hook_template(read, regions, names, log, t_start):
    """Build the fixture list from the hook-learned record shape.
    Returns [(date, home_id, away_id)] sorted by date, or None (the
    caller then runs the memory loader). League-agnostic: the team fields
    are the exact dwords the game passes to the hook, so no slot table,
    bit-field calibration or team knowledge is needed."""
    if not names:
        log("hook-template: team names are not loaded, the record teams "
            "cannot be verified")
        return None
    caps = [c for c in _CAPTURES if c.get("win")]
    if not caps:
        # Nothing simmed this session: try the saved layout. On failure
        # return None (without a capture the hook flow could only repeat
        # the same scan).
        try:
            return _fixtures_saved_layout(read, regions, names, log,
                                          t_start)
        except LoadCancelled:
            raise
        except Exception as e:
            log("saved layout: error %s; falling back" % e)
            return None
    tmpl = _CACHE.get("tmpl") or {}
    date_offs = _captures_date_offsets(caps)
    if not date_offs and tmpl.get("date_off") is not None:
        date_offs = [tmpl["date_off"]]
    log("hook-template: %d captured match record(s) this session; date "
        "field candidate(s): %s"
        % (len(caps), ", ".join("+0x%X" % o for o in date_offs) or "none"))
    if not caps and not date_offs:
        log("hook-template: nothing learned yet (sim any one match with "
            "Attach & Hook on and the tool reads the real fixture record "
            "from the match hook); falling back to the memory search")
        return None
    fixtures = {}
    stride = 0
    date_off = None
    r13 = caps[-1]["r13"] if caps else None
    if r13:
        for st in range(0x140, 0x401, 4):
            _check_cancel()
            if _probe_stride(read, r13, st, names) >= 6:
                stride = st
                break
        if stride:
            log("hook-template: the match record sits in a contiguous "
                "array (stride 0x%X around 0x%X); walking it"
                % (stride, r13))
            if date_offs:
                date_off = _pick_date_offset(read, r13, stride, date_offs,
                                             log)
            recs = _walk_array(read, r13, stride, names, date_off, log)
            for (d, h, a) in recs:
                fixtures[(d, h, a)] = fixtures.get((d, h, a), 0) + 1
            log("hook-template: %d records in the captured match's array"
                % len(recs))
        else:
            log("hook-template: no contiguous record array around the "
                "captured match (tried strides 0x140..0x400); the "
                "records are scattered or pointer-linked, scanning "
                "memory for them instead")
    if date_off is None and date_offs and stride:
        date_off = date_offs[0]
    if date_offs and regions:
        scan_ods = [date_off] if date_off is not None else date_offs
        log("hook-template: scanning memory for every record of this "
            "shape (date field candidate(s): %s)..."
            % ", ".join("+0x%X" % o for o in scan_ods))
        found = _scan_template(read, regions, scan_ods, names, log)
        if date_off is None:
            best = None
            for od, recs_od in found.items():
                sc, st = _structural_score(sorted(recs_od.values()))
                log("hook-template: date field +0x%X: %d record(s), "
                    "structure score %.2f" % (od, len(recs_od), sc))
                if recs_od and (best is None or sc > best[0]):
                    best = (sc, od)
            if best:
                date_off = best[1]
                log("hook-template: date field +0x%X chosen by schedule "
                    "structure" % date_off)
        recs_scan = found.get(date_off, {}) if date_off is not None else {}
        new = 0
        for (d, h, a) in recs_scan.values():
            if (d, h, a) not in fixtures:
                new += 1
            fixtures[(d, h, a)] = fixtures.get((d, h, a), 0) + 1
        log("hook-template: the scan found %d record(s), %d new"
            % (len(recs_scan), new))
    out = sorted(fixtures)
    if not out:
        log("hook-template: no fixture records matched; falling back to "
            "the memory search")
        return None
    sc, st = _structural_score(out)
    log("hook-template: %d fixtures, %d distinct teams, %d self-plays, "
        "%.0f%% of pairings also have the reverse fixture, median %d "
        "distinct opponents per team (score %.2f)"
        % (st["n"], st["teams"], st["selfplay"], 100 * st["recip"],
           st["opp_med"], sc))
    if st["selfplay"] > max(2, 0.05 * st["n"]):
        log("hook-template: these records fail the structure check (%d "
            "self-plays) - they are not the fixture list; falling back "
            "to the memory search" % st["selfplay"])
        return None
    if st["n"] >= 100 and st["recip"] < 0.08 and st["opp_med"] < 4:
        log("hook-template: WARNING: few reciprocal pairings (the league "
            "schedule may not be stored in this record shape, or the "
            "season barely started); check the list before queueing")
    _CACHE["tmpl"] = {"date_off": date_off, "stride": stride}
    if caps and date_off is not None:
        _layout_save(date_off, stride, caps, st["n"], log)
    log("hook-template: using the hook-learned records; the team fields "
        "are the exact ones the match hook reads, so the team mapping is "
        "verified by the game itself (%.0f s)"
        % (time.time() - t_start))
    if date_off is None:
        log("hook-template: WARNING: no date field was found; the list "
            "has no dates and the Today filter cannot work - send the "
            "log")
    return out


def _read_extra_runs(read, runs, seen, log, maxruns=12):
    """read every run of dated records (league, cups, Champions League...)
    and return the records not already in `seen` (a set of raw bytes)."""
    out = []
    runs = sorted(runs, key=lambda x: -x[1])
    keep = []
    for (b, n) in runs:
        if _run_quality(read, b, n) > 0:
            keep.append((b, n))
        else:
            log("  skipping run at 0x%X (%d records): text/junk, not fixtures"
                % (b, n))
    runs = keep
    log("extra runs: %d run(s) of dated records found (>= 8 records), "
        "reading up to %d" % (len(runs), maxruns))
    for (b, n) in runs[:maxruns]:
        try:
            data = read(b, n * FIX_REC_SIZE)
        except GameError:
            parts = []
            for i in range(n):
                try:
                    parts.append(read(b + i * FIX_REC_SIZE, FIX_REC_SIZE))
                except GameError:
                    parts.append(b"\0" * FIX_REC_SIZE)
            data = b"".join(parts)
        new = dup = junk = 0
        dts = []
        for i in range(n):
            raw = data[i * FIX_REC_SIZE:(i + 1) * FIX_REC_SIZE]
            d = _u32(raw, FIX_DATE_OFF)
            if not _rec_ok(raw) or _rec_texty(raw):
                junk += 1
                continue
            if raw in seen:
                dup += 1
                continue
            seen.add(raw)
            out.append((d, raw))
            dts.append(d)
            new += 1
        log("  run at 0x%X: %d records, %d new, %d already loaded%s%s"
            % (b, n, new, dup,
               ", %d text/junk skipped" % junk if junk else "",
               (", dates %s..%s" % (date_str(min(dts)), date_str(max(dts))))
               if dts else ""))
    return out


def _log_extra_mapping(read, F, stride, recs, n_main, names, log):
    """say honestly how many records of the other runs map to real teams."""
    ex = recs[n_main:]
    if not ex:
        return
    ok = bad = 0
    badl = []
    for (d, raw) in ex:
        try:
            h = _norm(_u32(read(F + _u16(raw, FIX_HOMEIDX_OFF) * stride, 4)))
            a = _norm(_u32(read(F + _u16(raw, FIX_AWAYIDX_OFF) * stride, 4)))
        except GameError:
            h = a = -1
        if h in names and a in names:
            ok += 1
        else:
            bad += 1
            if len(badl) < 8:
                badl.append("%s slots %d/%d -> ids %d/%d"
                            % (date_str(d), _u16(raw, FIX_HOMEIDX_OFF),
                               _u16(raw, FIX_AWAYIDX_OFF), h, a))
    log("other runs: %d of %d records map to real teams with the league "
        "slot table, %d do NOT (cup/CL slots may live in another table)"
        % (ok, len(ex), bad))
    for x in badl:
        log("  unmapped: " + x)
    if bad:
        sl = sorted(set(_u16(r[1], o) for r in ex
                        for o in (FIX_HOMEIDX_OFF, FIX_AWAYIDX_OFF)))
        log("  slot values used by the other runs: %d distinct, min %d max %d"
            % (len(sl), sl[0], sl[-1]))
        for (d, raw) in ex[:6]:
            log("  raw %s  %s" % (date_str(d), raw.hex()))


def _discover_direct(read, regions, names, log, why):
    """find the fixture list in memory when the calendar capture has
    no usable data (the hook never fired, or every captured index is
    junk). A still-valid cached result is reused first, so no scan
    (and no memory regions) are needed then. Returns
    discover_fixtures(...) result or None."""
    if not regions and not (_CACHE.get("fix") and _cache_fresh()):
        log("calendar capture unusable (%s), and the memory regions are "
            "unavailable; cannot search for the fixture list" % why)
        return None
    log("calendar capture unusable (%s); searching memory for the fixture "
        "list directly..." % why)
    return discover_fixtures(read, regions or [], 0, [], names or {}, log)


def _fixtures_direct(read, regions, names, log, t_start, why):
    """direct discovery with a run fallback. If the best record run
    cannot be mapped/calibrated (seen after a crash: records with extra
    non-zero bytes, calibration fails), the other dated-record runs found
    in memory are tried before giving up. Returns the fixture list or
    None (the caller then raises its usual error)."""
    d = _discover_direct(read, regions, names, log, why)
    if d is None:
        return None
    fb, sb, idxs = d
    try:
        return _fixtures_from_array(read, regions, fb, sb, tuple(idxs),
                                    names, log, t_start,
                                    legacy_fallbacks=True)
    except GameError as e:
        others = [(b, n) for (b, n) in _RUNS if b != fb][:5]
        if not others:
            raise
        log("the selected run could not be used (%s); trying %d other "
            "run(s) before giving up" % (e, len(others)))
        for (b, n) in others:
            try:
                log("  retrying with the run at 0x%X (%d records)" % (b, n))
                return _fixtures_from_array(read, regions, b, None,
                                            tuple(range(n)), names, log,
                                            t_start, legacy_fallbacks=True)
            except GameError as e2:
                log("  run 0x%X unusable: %s" % (b, e2))
        raise


_ANCHOR = {"pairs": set()}   # (home, away) ids seen by the match hook
_HOOK_PAIRS = set()           # (home, away) ids from the hook-call ring,
                              # kept even when the match record cannot be captured


def _anchor_set(log):
    """The hook-captured matches (exact team ids the game passed to the
    hook) are the ground truth the loaded list must contain; the ids
    from the hook-call ring count too - they are known even when the
    record itself could not be captured."""
    pairs = set()
    for c in _CAPTURES:
        if c.get("home") and c.get("away"):
            pairs.add((c["home"], c["away"]))
    pairs |= _HOOK_PAIRS
    _ANCHOR["pairs"] = pairs
    if pairs:
        log("anchor: %d match(es) seen by the hook: %s; the loaded list "
            "must contain them or it is rejected"
            % (len(pairs), ", ".join("%d v %d" % p for p in sorted(pairs))))
    else:
        log("anchor: no match seen by the hook this session, so the "
            "list can only be checked by structure (sim one match with "
            "Attach & Hook on for a stronger check)")
    return pairs


def _anchor_check(out, log):
    """Return True when every anchor pairing is in `out` (either
    orientation is accepted, with a note). No anchor -> True."""
    pairs = _ANCHOR["pairs"]
    if not pairs:
        return True
    have = set((h, a) for (_d, h, a) in out)
    ok = True
    for (h, a) in sorted(pairs):
        if (h, a) in have:
            log("anchor: hook match %d v %d IS in the loaded list" % (h, a))
        elif (a, h) in have:
            log("anchor: hook match %d v %d found only with home/away "
                "reversed in the list; accepted" % (h, a))
        else:
            log("anchor: hook match %d v %d is NOT in the loaded list"
                % (h, a))
            ok = False
    return ok


def _learn_today_offset(out, log):
    """Set the date field offset used for 'Today' from the capture:
    the offset whose date, with the hook home/away, is a list entry."""
    caps = [c for c in _CAPTURES if c.get("win")]
    if not caps:
        return
    offs = _captures_date_offsets(caps)
    fx = set(out)
    best = None
    for o in offs:
        hit = 0
        for c in caps:
            try:
                d = _u32(c["win"], CAP_BACK + o)
            except Exception:
                continue
            if (d, c["home"], c["away"]) in fx or \
               (d, c["away"], c["home"]) in fx:
                hit += 1
        if hit and (best is None or hit > best[0]):
            best = (hit, o)
    if best:
        _CACHE["tmpl"] = {"date_off": best[1], "stride": 0}
        log("today: record date field +0x%X gives a (date, home, away) "
            "that is in the list for %d capture(s)" % (best[1], best[0]))
    else:
        _CACHE.pop("tmpl", None)
        log("today: no record date field matches a list entry; the "
            "Today date will not be taken from the hook")


def read_fixtures(read, cal_data_addr, log, regions=None, names=None):
    """Load the fixtures; return [(date_int, home_id, away_id), ...].

    ONE path only: the calendar-capture pointer chain plus the
    standings-index mapping. If the calendar capture is missing or
    broken, the load fails fast and says what to do instead of
    searching memory for minutes."""
    _anchor_set(log)
    out = _read_fixtures_calendar(read, cal_data_addr, log, regions=regions,
                             names=names)
    _learn_today_offset(out, log)
    return out


def _regions_around(regions, center, span=0x4000000):
    """the memory regions, clipped to +/-span around an address. The
    schedule's record runs sit in the same heap area as the fixture
    array, so the cup runs are found without scanning all of memory."""
    lo, hi = center - span, center + span
    out = []
    for (b, s) in regions or []:
        a = max(b, lo)
        e = min(b + s, hi)
        if a < e:
            out.append((a, e - a))
    return out


def _derive_array_indices(read, fixture_base, log):
    """Empty calendar capture (count=0): no indices were recorded, so
    walk the fixture array itself and keep every record holding a valid
    date. Stops at the end of the fixture run. This lets Load fixtures
    work in a career whose calendar hook only ever fires with an empty
    schedule (season break, unusual career setups)."""
    out = []
    stale = 0
    t0 = time.time()
    for i in range(SANITY_MAX_FIX * 2):
        if time.time() - t0 > 30:
            log("  index scan timed out; keeping the %d found" % len(out))
            break
        try:
            raw = read(fixture_base + i * FIX_REC_SIZE, FIX_REC_SIZE)
        except GameError:
            stale += 1
        else:
            if _date_ok(_u32(raw, FIX_DATE_OFF)) and not _rec_texty(raw):
                out.append(i)
                stale = 0
                continue
            stale += 1
        if out and stale >= 64:
            break
        if not out and i >= 512:
            break
    log("derived %d fixture indices by scanning the fixture array (the "
        "calendar capture had none)" % len(out))
    return tuple(out)


def _read_fixtures_calendar(read, cal_data_addr, log, regions=None, names=None):
    """Calendar capture -> pointer chain -> standings mapping.
    Every failure is fast and says the next step."""
    del _RUNS[:]
    _META.clear()
    t_start = time.time()
    if cal_data_addr is None:
        raise GameError(
            "the Calendar hook is not installed, and Load fixtures needs "
            "it now (the old slow memory search is gone - it picked wrong "
            "lists). Tick the 'Calendar hook' box at the top, click "
            "Attach & Hook (it adds the calendar hook to the running "
            "game, no restart needed), sim one day, then click Load "
            "fixtures again.")
    progress(5, "reading calendar capture")
    base_ptr = _u64(read(cal_data_addr, 8))
    count = _u32(read(cal_data_addr + 8, 4))
    try:
        ser = _u64(read(cal_data_addr + (CAL_SER_OFF - CAL_DATA_OFF), 8))
    except GameError:
        ser = 0
    log("calendar capture: basePtr=0x%X, count=%d, calendar fire #%d"
        % (base_ptr, count, ser))
    if not ser:
        log("NOTE: the calendar hook in the game looks like an older "
            "tool version (no fire serial). Click Disable hooks, then "
            "Attach & Hook again, so identity tracking works.")
    indices = None
    if (not base_ptr or not count or (count & 0x80000000)) \
            and _CAL_SNAP["count"]:
        # The hook overwrites its cave on every call, and empty
        # calendar calls (the Calendar screen fires it constantly)
        # wipe good captures - the poll loop keeps the newest valid
        # capture in _CAL_SNAP for exactly this case.
        base_ptr = _CAL_SNAP["base"]
        count = _CAL_SNAP["count"]
        indices = _CAL_SNAP["indices"]
        age = int(time.time() - (_CAL_SNAP["at"] or time.time()))
        log("the live cave was overwritten by an empty calendar "
            "call; using the capture stored %d s ago "
            "(basePtr=0x%X, count=%d)" % (age, base_ptr, count))
    if count & 0x80000000:
        raise GameError(
            "the calendar hook saw invalid schedule pointers and skipped "
            "its own capture. Sim one day, then click Load fixtures "
            "again; if this repeats, send this log.")
    if base_ptr == 0 or not _plausible_ptr(base_ptr):
        raise GameError(
            "the Calendar hook has not fired yet, so there is nothing to "
            "read. Sim one day in the career, then click Load fixtures "
            "again (it is fast once the hook has fired). No need to open "
            "the Calendar screen - staying on the career main screen "
            "works best. If it still fails after a sim, send this log.")
    if count == 0:
        log("the calendar capture is empty (the hook fired with an "
            "empty schedule, e.g. at a season break) but the calendar "
            "struct is there; reading the fixture list by structure")
        indices = ()
    if count > CAL_MAX:
        log("WARNING: calendar count %d looks wrong; clamped to %d"
            % (count, CAL_MAX))
        count = CAL_MAX
    if indices is None:
        indices = struct.unpack("<%dI" % count,
                                read(cal_data_addr + 12, count * 4))
    log("captured indices (first 30): %s" % list(indices[:30]))
    n_raw = len(indices)
    indices = tuple(i for i in indices if i < IDX_MAX)
    if len(indices) != n_raw:
        log("dropped %d junk captured indices (>= %d); %d left"
            % (n_raw - len(indices), IDX_MAX, len(indices)))
    if not indices and count:
        raise GameError("the captured calendar data holds no usable "
                        "fixture indices. Sim one day, then click Load "
                        "fixtures again; if it still fails, send this "
                        "log.")
    try:
        log("dump of the captured struct at 0x%X:" % base_ptr)
        _qwords(read(base_ptr, 0x100), base_ptr, log, 0x100)
    except GameError as e:
        log("  (could not dump: %s)" % e)

    def try_chain(p1_off, quiet=False):
        """Follow the pointer chain from basePtr+p1_off.
        Returns (fixture_base, standings) or None. Logs every hop."""
        def hop(addr, name):
            v = _u64(read(addr, 8))
            if not quiet:
                log("  [0x%X] (%s) = 0x%X" % (addr, name, v))
            return v
        try:
            p1 = hop(base_ptr + p1_off, "basePtr+0x%X" % p1_off)
            if not _plausible_ptr(p1):
                return None
            fl = hop(p1 + 0x60, "p1+0x60 fixture list")
            if not _plausible_ptr(fl):
                return None
            fixture_base = hop(fl + 0x30, "fixtureList+0x30 fixtures")
            if not _plausible_ptr(fixture_base):
                return None
            sl = hop(p1 + 0x88, "p1+0x88 standings list")
            if not _plausible_ptr(sl):
                return None
            standings = hop(sl + 0x30, "standingsList+0x30 standings")
            if not _plausible_ptr(standings):
                return None
            probe = indices[0] if indices else 0
            raw = read(fixture_base + probe * FIX_REC_SIZE, FIX_REC_SIZE)
            if not _date_ok(_u32(raw, FIX_DATE_OFF)):
                if not quiet:
                    log("  sanity check failed: first fixture date = %d"
                        % _u32(raw, FIX_DATE_OFF))
                return None
            return fixture_base, standings
        except GameError as e:
            if not quiet:
                log("  chain broke: %s" % e)
            return None

    chain = try_chain(0x18)
    if chain is None:
        log("the captured calendar struct does not match the expected "
            "layout; scanning it for the fixture list...")
        for off in range(0x00, 0x200, 8):
            if off == 0x18:
                continue
            chain = try_chain(off, quiet=True)
            if chain:
                log("  found the fixture list at basePtr+0x%X" % off)
                break
    if chain is None:
        raise GameError(
            "the captured calendar struct does not point at the fixture "
            "list this time (every pointer hop is logged above). Sim one "
            "more day and click Load fixtures again; if it keeps "
            "failing, send this log.")
    fixture_base, standings = chain
    progress(30, "reading fixture records")
    global _CAREER_FP
    _CAREER_FP = (base_ptr, fixture_base, standings)
    hints = base_ptr
    if not indices:
        indices = _derive_array_indices(read, fixture_base, log)
        if not indices:
            raise GameError(
                "the fixture array holds no dated records this time. "
                "Sim one day, then click Load fixtures again; if it "
                "keeps failing, send this log.")
        return _fixtures_from_array(read, regions, fixture_base,
                                    standings, indices, names, log,
                                    t_start, structural=True, hunt_nodes=hints)
    try:
        return _fixtures_from_array(read, regions, fixture_base,
                                    standings, indices, names, log,
                                    t_start, hunt_nodes=hints)
    except GameError as e:
        if "mapped only" not in str(e):
            raise
        log("the captured indices do not map to this career's teams; "
            "retrying by scanning the fixture array directly")
        indices = _derive_array_indices(read, fixture_base, log)
        if not indices:
            raise
        return _fixtures_from_array(read, regions, fixture_base,
                                    standings, indices, names, log,
                                    t_start, structural=True, hunt_nodes=hints)


# The legacy loader. The tool NEVER calls this anymore (Load fixtures
# uses the calendar-capture loader); it stays only so --selftest can
# still exercise the old scan helpers.
def _read_fixtures_legacy(read, cal_data_addr, log, regions=None, names=None,
                          use_template=True):
    """Load the fixtures; return [(date_int, home_id, away_id), ...].

    cal_data_addr may be None (calendar capture hook not installed)
    - the loader is built for the career main screen and never needs the
    Calendar screen; a live calendar capture is only a shortcut. Every
    pointer hop is validated and logged, so a failure in the log shows
    the exact step and the values seen there.
    """
    del _RUNS[:]
    _META.clear()
    t_start = time.time()
    # The hook-learned fixture records are tried FIRST (their team
    # fields are the exact ones the match hook reads, so the mapping is
    # verified by the game itself). Without a capture or cached template
    # this is skipped and everything below runs unchanged.
    if regions and use_template:
        try:
            out = _fixtures_hook_template(read, regions, names, log,
                                          t_start)
        except LoadCancelled:
            raise
        except Exception as e:
            log("hook-template load error: %s" % e)
            out = None
        if out:
            return out
    if cal_data_addr is None:
        out = _fixtures_direct(
            read, regions, names, log, t_start,
            "the calendar capture hook is not installed (it is optional; "
            "the fixtures are read straight from career memory)")
        if out is not None:
            return out
        raise GameError(
            "the fixture list was not found in the game's memory. Sit on "
            "the career main screen (the one showing your next match), "
            "wait a few seconds, then click Load fixtures again. If it "
            "keeps failing, use 'Copy log' and send the full log (also "
            "saved in matchfixer_log.txt).")
    progress(5, "reading calendar capture")
    base_ptr = _u64(read(cal_data_addr, 8))
    count = _u32(read(cal_data_addr + 8, 4))
    log("calendar capture: basePtr=0x%X, count=%d" % (base_ptr, count))
    if count & 0x80000000:
        out = _fixtures_direct(
            read, regions, names, log, t_start,
            "the calendar hook saw invalid schedule pointers and skipped "
            "its own capture (safety flag; nothing was read)")
        if out is not None:
            return out
        raise GameError(
            "the fixture list was not found in the game's memory. Sit on "
            "the career main screen, wait a few seconds, then click Load "
            "fixtures again. If it keeps failing, send the full log.")
    if base_ptr == 0 or count == 0:
        out = _fixtures_direct(read, regions, names, log, t_start,
                               "the calendar hook has not fired (the "
                               "Calendar screen was never opened - it is "
                               "not needed)")
        if out is not None:
            return out
        raise GameError(
            "the fixture list was not found in the game's memory. Sit on "
            "the career main screen (the one showing your next match), "
            "wait a few seconds, then click Load fixtures again. If it "
            "keeps failing, use 'Copy log' and send the full log (also "
            "saved in matchfixer_log.txt).")
    if not _plausible_ptr(base_ptr):
        raise GameError("captured calendar pointer 0x%X is not a valid "
                        "address. Sit on the career main screen, wait a "
                        "second, then click Load fixtures again."
                        % base_ptr)
    if count > CAL_MAX:
        log("WARNING: calendar count %d looks wrong; clamped to %d"
            % (count, CAL_MAX))
        count = CAL_MAX
    indices = struct.unpack("<%dI" % count, read(cal_data_addr + 12, count * 4))
    log("captured indices (first 30): %s" % list(indices[:30]))
    n_raw = len(indices)
    indices = tuple(i for i in indices if i < IDX_MAX)
    if len(indices) != n_raw:
        log("dropped %d junk captured indices (>= %d); %d left"
            % (n_raw - len(indices), IDX_MAX, len(indices)))
    if not indices:
        out = _fixtures_direct(read, regions, names, log, t_start,
                               "every captured index is junk")
        if out is not None:
            return out
        raise GameError("the captured calendar data holds no usable "
                        "fixture indices, and the memory search found no "
                        "fixture list. Sit on the career main screen, "
                        "wait a second, then click Load fixtures again; "
                        "if it still fails, send this log.")
    try:
        log("dump of the captured struct at 0x%X:" % base_ptr)
        _qwords(read(base_ptr, 0x100), base_ptr, log, 0x100)
    except GameError as e:
        log("  (could not dump: %s)" % e)

    def try_chain(p1_off, quiet=False):
        """Follow the pointer chain from basePtr+p1_off.
        Returns (fixture_base, standings) or None. Logs every hop."""
        def hop(addr, name):
            v = _u64(read(addr, 8))
            if not quiet:
                log("  [0x%X] (%s) = 0x%X" % (addr, name, v))
            return v
        try:
            p1 = hop(base_ptr + p1_off, "basePtr+0x%X" % p1_off)
            if not _plausible_ptr(p1):
                return None
            fl = hop(p1 + 0x60, "p1+0x60 fixture list")
            if not _plausible_ptr(fl):
                return None
            fixture_base = hop(fl + 0x30, "fixtureList+0x30 fixtures")
            if not _plausible_ptr(fixture_base):
                return None
            sl = hop(p1 + 0x88, "p1+0x88 standings list")
            if not _plausible_ptr(sl):
                return None
            standings = hop(sl + 0x30, "standingsList+0x30 standings")
            if not _plausible_ptr(standings):
                return None
            probe = indices[0] if indices else 0
            raw = read(fixture_base + probe * FIX_REC_SIZE, FIX_REC_SIZE)
            if not _date_ok(_u32(raw, FIX_DATE_OFF)):
                if not quiet:
                    log("  sanity check failed: first fixture date = %d"
                        % _u32(raw, FIX_DATE_OFF))
                return None
            return fixture_base, standings
        except GameError as e:
            if not quiet:
                log("  chain broke: %s" % e)
            return None

    chain = try_chain(0x18)
    if chain is None:
        log("the captured calendar struct does not match the expected "
            "layout; scanning it for the fixture list...")
        for off in range(0x00, 0x200, 8):
            if off == 0x18:
                continue
            chain = try_chain(off, quiet=True)
            if chain:
                log("  found the fixture list at basePtr+0x%X" % off)
                break
    if chain is None:
        log("the old method failed, trying self-discovery...")
        d = discover_fixtures(read, regions, base_ptr, list(indices),
                              names or {}, log)
        if d is None:
            raise GameError(
                "could not find the fixture list. Use 'Copy log' and send "
                "the full log (also saved in matchfixer_log.txt).")
        fixture_base, standings, indices = d
        indices = tuple(indices)
    else:
        fixture_base, standings = chain
    return _fixtures_from_array(read, regions, fixture_base, standings,
                                indices, names, log, t_start,
                                legacy_fallbacks=True)


def _rescue_unmapped(read, base_ptr, unmapped, names, idxout, log):
    """Decode fixture records the main standings list could not map.

    Modded careers keep some competitions (cups, custom tournaments) in
    their own team tables; those fixture records index that table, not
    the standings list. The calendar struct holds pointers to these
    structures, so its pointers (and their pointers) are tried as team
    tables: directly, as a list wrapper's +0x30 array, and as a node's
    +0x88 -> +0x30 standings chain. A record decodes only when exactly
    one table gives two different real team ids for its indices; a
    random address essentially never does, and conflicting tables make
    the record ambiguous, so it stays unmapped. Decoded fixtures join
    idxout and _META. Returns the still unmapped records as (date, raw).
    """
    nodes = [base_ptr]
    seen_n = {base_ptr}
    tables = []
    seen_t = set()

    def add_table(t):
        if t and _plausible_ptr(t) and t not in seen_t:
            seen_t.add(t)
            tables.append(t)

    depth1 = []
    try:
        block = read(base_ptr, 0x140)
        for off in range(0, 0x140 - 7, 8):
            q = struct.unpack_from("<Q", block, off)[0]
            if _plausible_ptr(q):
                depth1.append(q)
    except GameError:
        pass
    for q in depth1:
        if q in seen_n:
            continue
        seen_n.add(q)
        nodes.append(q)
    for node in nodes:
        try:
            block = read(node, 0x140)
        except GameError:
            continue
        for off in range(0, 0x140 - 7, 8):
            q = struct.unpack_from("<Q", block, off)[0]
            if not _plausible_ptr(q):
                continue
            add_table(q)
            try:
                add_table(_u64(read(q + 0x30, 8)))
            except GameError:
                pass
            try:
                sl = _u64(read(q + 0x88, 8))
                if _plausible_ptr(sl):
                    add_table(_u64(read(sl + 0x30, 8)))
            except GameError:
                pass
            if len(tables) >= 64:
                break
        if len(tables) >= 64:
            break
    log("looking for cup/secondary team tables (%d candidate(s)) to map "
        "the %d record(s) the standings list could not"
        % (len(tables), len(unmapped)))
    still = []
    rescued = []
    for (d, raw, hidx, aidx) in unmapped:
        pairs = set()
        for t in tables:
            try:
                h = _u32(read(t + hidx * STAND_REC_SIZE
                              + STAND_TEAMID_OFF, 4))
                a = _u32(read(t + aidx * STAND_REC_SIZE
                              + STAND_TEAMID_OFF, 4))
            except GameError:
                continue
            if h in names and a in names and h != a:
                pairs.add((h, a))
        if len(pairs) == 1:
            h, a = next(iter(pairs))
            rescued.append((d, h, a, raw))
        else:
            still.append((d, raw))
    if rescued:
        for (d, h, a, raw) in rescued:
            idxout.append((d, h, a))
            _META.setdefault((d, h, a), raw)
        log("  decoded %d fixture(s) via cup/secondary team tables:"
            % len(rescued))
        for (d, h, a, _raw) in rescued[:15]:
            log("    %s  %s vs %s"
                % (date_str(d), names.get(h, str(h)),
                   names.get(a, str(a))))
    return still


def _fixtures_from_array(read, regions, fixture_base, standings, indices,
                         names, log, t_start, legacy_fallbacks=False,
                         structural=False, hunt_nodes=None):
    """Read, map and validate the fixtures of an already located fixture
    array. Shared by the calendar path and the direct discovery.

    legacy_fallbacks is True only when called from _read_fixtures_legacy,
    which the tool never calls (it is kept for --selftest): then the old
    slot-table / calibration fallbacks still run, so the selftest
    exercises them exactly as before. The live loader passes False: the
    standings-index mapping is the only mapping."""
    out = []
    skipped = 0
    junk = 0
    recs = []
    for idx in indices:
        try:
            raw = read(fixture_base + idx * FIX_REC_SIZE, FIX_REC_SIZE)
        except GameError:
            skipped += 1
            continue
        if _date_ok(_u32(raw, FIX_DATE_OFF)):
            if _rec_texty(raw):
                junk += 1
                continue
            recs.append((_u32(raw, FIX_DATE_OFF), raw))
    if junk:
        log("skipped %d text/junk record(s) in the fixture array (valid "
            "date, but the record is a piece of text)" % junk)
    n_main = len(recs)
    if regions:
        if not _RUNS and _CACHE.get("runs") and _cache_fresh():
            _RUNS[:] = [tuple(x) for x in _CACHE["runs"]]
            log("reusing the %d cached record runs (no new memory scan)"
                % len(_RUNS))
        if not _RUNS:
            # the cup/CL record runs sit in the same heap area as
            # the fixture array, so only the memory near it is scanned
            # (a second or two) instead of all of memory (20-60 s).
            near = _regions_around(regions, fixture_base)
            log("scanning the memory near the fixture array for other "
                "runs of dated records (Champions League / cups; %d MB "
                "only)..." % (sum(s for _b, s in near) // 0x100000))
            try:
                _RUNS[:] = _bases_by_runs(_scan_dates(read, near, log), 8)
            except Exception as e:
                log("run scan error: %s" % e)
        try:
            extra = _read_extra_runs(read, _RUNS, set(r[1] for r in recs), log)
        except Exception as e:
            log("extra runs error: %s" % e)
            extra = []
        recs = recs + extra
        _CACHE["runs"] = list(_RUNS)
        log("fixture records: %d main + %d from other runs = %d"
            % (n_main, len(extra), len(recs)))
    common_dates = [d for d, _c in collections.Counter(
        d for d, _r in recs).most_common(4)]
    log("raw fixture records (first 12 and every record on the busiest "
        "dates %s):"
        % ", ".join(date_str(d) for d in common_dates))
    shown = 0
    for (d, raw) in recs:
        if shown < 12 or d in common_dates:
            log("  %s  %s" % (date_str(d), raw.hex()))
            shown += 1
            if shown > 60:
                break
    # path A: index into standings (old layout)
    idxout = []
    anchors = {}
    okn = _team_ok(names)
    unmapped = []
    if standings is not None:
        for _ri, (d, raw) in enumerate(recs):
            try:
                hidx = _u16(raw, FIX_HOMEIDX_OFF)
                aidx = _u16(raw, FIX_AWAYIDX_OFF)
                h = _u32(read(standings + hidx * STAND_REC_SIZE + STAND_TEAMID_OFF, 4))
                a = _u32(read(standings + aidx * STAND_REC_SIZE + STAND_TEAMID_OFF, 4))
            except GameError:
                if _ri < n_main:
                    unmapped.append((d, raw, hidx, aidx))
                continue
            idxout.append((d, h, a))
            _META.setdefault((d, h, a), raw)
            if names and h in names and a in names:
                anchors.setdefault(hidx, set()).add(h)
                anchors.setdefault(aidx, set()).add(a)
            elif names and _ri < n_main:
                unmapped.append((d, raw, hidx, aidx))
        anchors = {u: next(iter(ids)) for u, ids in anchors.items()
                   if len(ids) == 1}
    else:
        log("standings-index mapping skipped: no standings list is known")
    rescued_n = 0
    if structural and names and unmapped and hunt_nodes:
        still = _rescue_unmapped(read, hunt_nodes, unmapped, names,
                                 idxout, log)
        rescued_n = len(unmapped) - len(still)
        if still:
            log("%d fixture record(s) match no team table at all; "
                "their dates and bytes follow (send this log if a "
                "match you expect is missing):" % len(still))
            for (d, raw) in still[:40]:
                log("  unmapped %s  %s" % (date_str(d), raw.hex()))
    good = (sum(1 for (d, h, a) in idxout[:n_main]
                if h in names and a in names)) if names else len(idxout)
    use_idx = bool(idxout) and (good >= 0.9 * n_main
                                or (structural
                                    and good >= max(50, 0.5 * n_main)))
    log("standings-index mapping: %d/%d fixtures have real team ids -> %s"
        % (good, n_main, "USED" if use_idx else "rejected"))
    if use_idx and structural and good < n_main:
        log("structural read: keeping the %d fixtures that map to real "
            "teams; %d array record(s) belong to other competition "
            "structures and were skipped" % (good, n_main - good))
    # the standings-index mapping is the ONLY mapping in the live
    # loader. The slot search and the bit-field calibration (the
    # multi-minute 1% stall, and the source of several wrong lists) run
    # only in the selftest-only legacy loader.
    if not use_idx and not legacy_fallbacks:
        raise GameError(
            "the standings list from the calendar capture mapped only "
            "%d of %d fixtures to real teams, so this capture does not "
            "describe the live schedule (stale or moved structures). "
            "Sim one more day and click Load fixtures again; if it "
            "keeps failing, send this log." % (good, n_main))
    sol = None
    if not use_idx and _CACHE.get("slot") and _cache_fresh():
        F, stride = _CACHE["slot"]
        tot = okc = 0
        used_slots = sorted(set(_u16(r[1], o) for r in recs[:n_main]
                                for o in (FIX_HOMEIDX_OFF, FIX_AWAYIDX_OFF)))
        try:
            for u in used_slots[:20]:
                v = _norm(_u32(read(F + u * stride, 4)))
                tot += 1
                if not names or v in names:
                    okc += 1
            if tot and okc >= 0.9 * tot:
                sol = (F, stride)
                log("reusing the cached slot table at 0x%X stride 0x%X "
                    "(checked, still valid)" % (F, stride))
        except GameError:
            sol = None
    if not use_idx and sol is None:
        try:
            sol = solve_standings(read, regions or [], recs[:n_main],
                                  names, log, fix_base=fixture_base,
                                  anchors=anchors)
        except Exception as e:
            log("standings search error: %s" % e)
    if sol:
        F, stride = sol
        _CACHE["slot"] = (F, stride)
        for (d, raw) in recs:
            try:
                h = _norm(_u32(read(F + _u16(raw, FIX_HOMEIDX_OFF) * stride, 4)))
                a = _norm(_u32(read(F + _u16(raw, FIX_AWAYIDX_OFF) * stride, 4)))
            except GameError:
                continue
            if h in names and a in names:
                out.append((d, h, a))
                _META.setdefault((d, h, a), raw)
        log("mapped %d of %d fixtures to real teams" % (len(out), len(recs)))
        _log_extra_mapping(read, F, stride, recs, n_main, names, log)
        usage = collections.Counter()
        for (_d, raw) in recs:
            usage[_u16(raw, FIX_HOMEIDX_OFF)] += 1
            usage[_u16(raw, FIX_AWAYIDX_OFF)] += 1
        for u, _c in usage.most_common(8):
            try:
                tid = _norm(_u32(read(F + u * stride, 4)))
            except GameError:
                continue
            log("slot %d -> %s (id %d)"
                % (u, names.get(tid, "?") if names else "?", tid))
    elif use_idx:
        progress(60, "mapping teams")
        out = [x for x in idxout if x[1] in names and x[2] in names] \
            if names else idxout
    else:
        cal = calibrate_team_fields(recs, names, log)
        if cal:
            hs, as_, bias = cal
            mask = (1 << 18) - 1
            for (d, raw) in recs:
                b = int.from_bytes(raw, "little")
                _t = (d, ((b >> hs) & mask) + bias,
                      ((b >> as_) & mask) + bias)
                out.append(_t)
                _META.setdefault(_t, raw)
        else:
            log("calibration failed: no bit field in the 0x28-byte record "
                "holds real team ids. Send this log (raw records above).")
    if out:
        # drop duplicate (date, home, away) copies (stale copies of
        # the schedule with different bytes); the first one is kept.
        seen_t = set()
        uniq = []
        for t in out:
            if t not in seen_t:
                seen_t.add(t)
                uniq.append(t)
        if len(uniq) != len(out):
            log("dropped %d duplicate (date, home, away) fixture(s) "
                "(stale copies of the same match)" % (len(out) - len(uniq)))
            out = uniq
    if out:
        # league-agnostic structural validation. A badly mapped list
        # (wrong run, wrong table, wrong fields) fails loudly here instead
        # of showing wrong teams; the direct loader then tries the next
        # candidate run.
        _sc, _st = validate_structure(out, log, names, n_main)
        bad = _st["selfplay"] > max(2, 0.05 * _st["n"])
        weak = _st["n"] >= 100 and _st["recip"] < 0.08 \
            and _st["opp_med"] < 4
        if bad or weak:
            raise GameError(
                "the mapped fixture list fails the structure check (%d "
                "self-plays, %.0f%% reciprocal pairings, median %d "
                "opponents per team); this record run is probably not "
                "the real fixture list"
                % (_st["selfplay"], 100 * _st["recip"], _st["opp_med"]))
        # sanity checks (thresholds tuned against a junk list seen in
        # testing: 6958 fixtures, 192 teams, 19% reciprocal; the teams
        # cap is a garbage ceiling only - real modded careers pass 150)
        if _st["teams"] > SANITY_MAX_TEAMS:
            raise GameError(
                "REJECTED: %d distinct teams (limit %d). A career list "
                "holds one league plus its cups; this looks like several "
                "leagues mixed or stale copies" % (_st["teams"],
                                                   SANITY_MAX_TEAMS))
        if _st["n"] > SANITY_MAX_FIX:
            raise GameError(
                "REJECTED: %d fixtures (limit %d); too many to be one "
                "season, probably stale copies" % (_st["n"],
                                                   SANITY_MAX_FIX))
        _mf = (good / n_main) if (names and n_main) else 1.0
        if _recip_veto(_st["n"], _st["recip"], _st["selfplay"],
                       _st["opp_med"], _mf):
            raise GameError(
                "REJECTED: only %.0f%% of pairings have a reverse "
                "fixture (need %.0f%%) and the list shows other junk "
                "signs (%d self-plays, median %d distinct opponents, "
                "%.0f%% mapped); not a league schedule"
                % (100 * _st["recip"], 100 * SANITY_MIN_RECIP,
                   _st["selfplay"], _st["opp_med"], 100 * _mf))
        if _st["n"] >= 300 and _st["recip"] < SANITY_MIN_RECIP:
            log("NOTE: only %.0f%% of pairings have a reverse fixture - "
                "consistent with a single round-robin league (each "
                "pairing is played once); accepted"
                % (100 * _st["recip"]))
        if not _anchor_check(out, log):
            raise GameError(
                "REJECTED: the match the game hook saw is not in this "
                "list, so these records are not the live schedule")
    if skipped:
        log("calendar: skipped %d invalid entries" % skipped)
    if not out:
        raise GameError("fixture data was read but no valid fixtures were "
                        "found in it. Sit on the career main screen and "
                        "click Load fixtures again; if it still fails, "
                        "send this log.")
    log("calendar: %d fixtures loaded (%.0f s total)"
        % (len(out), time.time() - t_start))
    return out


# ---------------------------------------------------------------------------
# Synthetic world for the self-test: a fake game memory in a dict.
# ---------------------------------------------------------------------------
# current date, competitions, leagues (all heuristics, all logged)
# ---------------------------------------------------------------------------
_LEAGUE_KEYS = [
    ("La Liga", ["real madrid", "barcelona", "atletico madrid", "sevilla",
                 "valencia", "villarreal", "real sociedad", "betis",
                 "athletic", "celta", "granada", "osasuna", "getafe",
                 "alaves", "cadiz", "eibar", "levante", "huesca",
                 "valladolid", "elche"]),
    ("Premier League", ["manchester city", "man city", "manchester united",
                        "man utd", "liverpool", "chelsea", "tottenham",
                        "arsenal", "leicester", "everton", "west ham",
                        "wolverhampton", "wolves", "aston villa", "leeds",
                        "newcastle", "southampton", "crystal palace",
                        "brighton", "burnley", "fulham", "west brom",
                        "sheffield"]),
    ("Serie A", ["juventus", "inter", "milan", "napoli", "atalanta",
                 "lazio", "roma", "fiorentina", "sassuolo", "verona",
                 "torino", "udinese", "bologna", "sampdoria", "genoa",
                 "cagliari", "spezia", "parma", "benevento", "crotone"]),
    ("Bundesliga", ["bayern", "dortmund", "leipzig", "leverkusen",
                    "wolfsburg", "frankfurt", "gladbach", "union berlin",
                    "freiburg", "hoffenheim", "mainz", "augsburg", "hertha",
                    "stuttgart", "koln", "werder", "bremen", "schalke",
                    "bielefeld"]),
    ("Ligue 1", ["paris", "psg", "marseille", "lyon", "monaco", "lille",
                 "rennes", "nice", "montpellier", "reims", "lens",
                 "bordeaux", "nantes", "strasbourg", "brest", "metz",
                 "angers", "lorient", "dijon", "nimes", "saint etienne",
                 "st etienne"]),
    ("Eredivisie", ["ajax", "psv", "feyenoord", "az", "vitesse", "utrecht",
                    "twente", "heerenveen", "groningen", "willem",
                    "sparta rotterdam", "heracles", "fortuna sittard",
                    "emmen", "zwolle", "venlo", "waalwijk"]),
    ("Liga NOS", ["benfica", "porto", "sporting", "braga", "guimaraes",
                  "vitoria", "famalicao", "gil vicente", "boavista",
                  "maritimo", "santa clara", "pacos", "tondela",
                  "moreirense", "rio ave", "belenenses", "portimonense",
                  "farense"]),
    ("Segunda Division", ["almeria", "girona", "mallorca", "espanyol",
                          "leganes", "tenerife", "zaragoza", "oviedo",
                          "las palmas", "malaga", "sporting gijon",
                          "mirandes", "ponferradina", "rayo vallecano",
                          "lugo", "fuenlabrada", "alcorcon", "castellon",
                          "sabadell", "cartagena", "logrones", "albacete"]),
    ("Championship", ["norwich", "watford", "brentford", "swansea",
                      "barnsley", "bournemouth", "reading", "cardiff",
                      "qpr", "stoke", "middlesbrough", "millwall",
                      "blackburn", "preston", "bristol city", "luton",
                      "huddersfield", "derby", "nottingham", "coventry",
                      "rotherham", "sheffield wednesday", "wycombe",
                      "birmingham"]),
    ("Serie B", ["empoli", "salernitana", "monza", "lecce", "venezia",
                 "spal", "cittadella", "brescia", "chievo", "pisa",
                 "frosinone", "reggina", "cremonese", "pordenone",
                 "ascoli", "vicenza", "cosenza", "pescara", "reggiana",
                 "entella"]),
    ("Ligue 2", ["troyes", "clermont", "toulouse", "grenoble",
                 "auxerre", "paris fc", "sochaux", "nancy", "valenciennes",
                 "le havre", "guingamp", "amiens", "caen", "niort",
                 "rodez", "quevilly", "pau", "dunkerque", "chambly",
                 "chateauroux"]),
    ("2. Bundesliga", ["bochum", "furth", "kiel", "hamburg", "hannover",
                       "karlsruhe", "heidenheim", "darmstadt", "paderborn",
                       "nurnberg", "erzgebirge", "fortuna dusseldorf",
                       "st. pauli", "jahn regensburg", "osnabruck",
                       "sandhausen", "wurzburger", "braunschweig"]),
]
CUP_LABEL = "Cup / Europe (cross-league)"
ALL_TXT = "(all)"


def _fold(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def match_teams(q, names, fcount=None):
    """Return [(tid, name, score)] for teams whose folded name matches the
    folded query, best first. score: 4 exact, 2 whole-word/prefix match,
    1 substring. Ties: more fixtures (fcount), then shorter name, then id.
    """
    fq = _fold(q)
    if not fq:
        return []
    word = re.compile(r"\b" + re.escape(fq))
    out = []
    for tid, n in (names or {}).items():
        fn = _fold(n)
        if not fn:
            continue
        if fn == fq:
            s = 4
        elif word.search(fn):
            s = 2
        elif fq in fn:
            s = 1
        else:
            continue
        out.append((tid, n, s))
    fc = fcount or {}
    out.sort(key=lambda t: (-t[2], -fc.get(t[0], 0), len(t[1]), t[0]))
    return out


def best_team(cands, fcount=None):
    """The winner of a match_teams list, or None when the top is tied."""
    if not cands:
        return None
    if len(cands) > 1:
        b, n = cands[0], cands[1]
        fc = fcount or {}
        if b[2] == n[2] and fc.get(b[0], 0) == fc.get(n[0], 0):
            return None
    return cands[0]


def parse_team_field(s, names, fcount=None):
    """Parse a Home/Away box: ANY/*/empty -> WILDCARD; a number (decimal or
    0x..); a 'Name (id N)' dropdown string; or a team name (exact or best
    match). Raises ValueError when the name is unknown or ambiguous."""
    s = (s or "").strip()
    if s.upper() in ("ANY", "*", ""):
        return WILDCARD
    m = re.match(r"^(.*) \(id (\d+)\)\s*$", s)
    if m:
        return int(m.group(2)) & 0xFFFFFFFF
    try:
        return int(s, 0) & 0xFFFFFFFF
    except ValueError:
        pass
    cands = match_teams(s, names, fcount)
    if not cands:
        raise ValueError("no team name contains %r - type the team ID "
                         "instead, or pick the match from the list above"
                         % s)
    b = best_team(cands, fcount)
    if b is None:
        raise ValueError("%r matches several teams: %s - type more "
                         "letters, or pick the match from the list above"
                         % (s, ", ".join("%s (%d)" % (n, t)
                                         for t, n, _s in cands[:4])))
    return b[0]


def _league_hits(team_names):
    """How many of the given team names match keywords of one real-world
    league (best league). Used to name league clusters and, in the slot
    search, to break the shift ambiguity between equally valid tables."""
    folded = [_fold(n) for n in team_names]
    best_n = 0
    for _lname, keys in _LEAGUE_KEYS:
        pats = [re.compile(r"\b" + re.escape(k) + r"\b") for k in keys]
        n = sum(1 for f in folded if any(p.search(f) for p in pats))
        if n > best_n:
            best_n = n
    return best_n


def name_league(team_names):
    """Best-effort league name for a group of team names, or None."""
    folded = [_fold(n) for n in team_names]
    best, best_n = None, 0
    for lname, keys in _LEAGUE_KEYS:
        pats = [re.compile(r"\b" + re.escape(k) + r"\b") for k in keys]
        n = sum(1 for f in folded if any(p.search(f) for p in pats))
        if n > best_n:
            best, best_n = lname, n
    if best_n >= 3 and best_n >= 0.35 * len(folded):
        return best
    return None


def build_leagues(fixtures, names):
    """Group teams into leagues from who plays whom. League mates play
    (almost) the same set of opponents; cup/European opponents do not
    overlap. Returns (team_id -> cluster index, [cluster name])."""
    nb = {}
    for (_d, h, a) in fixtures:
        if h == a:
            continue
        nb.setdefault(h, set()).add(a)
        nb.setdefault(a, set()).add(h)
    cl = {}
    clusters = []
    for t in sorted(nb, key=lambda x: (-len(nb[x]), x)):
        if t in cl or len(nb[t]) < 5:
            continue
        mates = set([t])
        for u in nb[t]:
            if u in cl or len(nb[u]) < 5:
                continue
            ov = len(nb[u] & nb[t])
            if ov >= 0.6 * min(len(nb[u]), len(nb[t])):
                mates.add(u)
        if len(mates) < 6:
            continue
        for m in mates:
            cl[m] = len(clusters)
        clusters.append(sorted(mates))
    cnames = []
    used = {}
    for c in clusters:
        tn = [names.get(t, str(t)) for t in c] if names else [str(t) for t in c]
        nm = name_league(tn)
        if nm is None:
            nm = "Other league (%s, %s...)" % (tn[0], tn[1])
        used[nm] = used.get(nm, 0) + 1
        if used[nm] > 1:
            nm = "%s #%d" % (nm, used[nm])
        cnames.append(nm)
    return cl, cnames


def classify_fixtures(fixtures, cl, cnames):
    """Return {(date, home, away): (competition label, set of league names)}.
    Same-league tie -> that league (a repeated home/away pair is flagged
    as possibly a domestic cup tie). Anything else -> CUP_LABEL."""
    seen = collections.Counter((h, a) for (_d, h, a) in fixtures)
    out = {}
    for f in fixtures:
        _d, h, a = f
        ch, ca = cl.get(h), cl.get(a)
        leagues = set(cnames[c] for c in (ch, ca) if c is not None)
        if ch is not None and ch == ca:
            lab = cnames[ch]
            if seen[(h, a)] > 1:
                lab += " / cup (unclear)"
        else:
            lab = CUP_LABEL
        out[f] = (lab, leagues)
    return out


def club_scope(info, tid):
    """What a club plays in. info = {(date, h, a): (label, leagues)}.
    Returns (own league labels, cup team set). Cup / European matches are
    kept only when BOTH teams are in the cup team set: the club plus every
    cross-league opponent of the club (so its own ties and the other
    matches of the same group/round show, other leagues do not)."""
    own = set()
    cup = set([tid])
    for f, (lab, _lg) in info.items():
        if f[1] != tid and f[2] != tid:
            continue
        if lab == CUP_LABEL:
            cup.add(f[1])
            cup.add(f[2])
        else:
            own.add(lab.split(" / cup (unclear)")[0])
    return own, cup


def scope_keeps(f, lab, own, cup):
    if lab == CUP_LABEL:
        return f[1] in cup and f[2] in cup
    return lab.split(" / cup (unclear)")[0] in own


def detect_played_bit(recs, log=None):
    """Look for a bit in the 0x28-byte record that splits the fixtures
    into an earlier (played) group and a later (unplayed) group.
    recs = [(date_int, raw)]. Returns the first date that is NOT played,
    or None when nothing convincing exists.

    Tolerant split. A perfectly clean split with both sides >=
    max(5, n//20) records and no month boundary almost never happens in
    a real career: junk records (freed
    memory reused by text buffers) sit inside the played date range with
    the unplayed byte pattern, the first days of a season have only a
    handful of played matches, and early in a month the last played and
    first unplayed matches always sit in different months. Now a split
    may have a few outliers and small sides, and a month-boundary split
    is accepted when at least two independent byte/bits agree on it (a
    real played flag flips several bytes at once: status, score fields).
    Every candidate and the decision are logged."""
    n = len(recs)
    if n < 20:
        if log:
            log("  too few fixture records (%d) to look for a played flag"
                % n)
        return None
    skip = set(range(FIX_DATE_OFF, FIX_DATE_OFF + 4)) | set(
        (FIX_HOMEIDX_OFF, FIX_HOMEIDX_OFF + 1,
         FIX_AWAYIDX_OFF, FIX_AWAYIDX_OFF + 1))
    min_side = max(3, n // 100)
    max_err = max(2, n // 25)
    srecs = sorted(recs)
    dates = [d for d, _raw in srecs]
    by_split = {}   # first unplayed date -> [(off, bit, errors, past, fut)]
    for off in range(FIX_REC_SIZE):
        if off in skip:
            continue
        for bit in range(8):
            flags = [(raw[off] >> bit) & 1 for _d, raw in srecs]
            for want in (1, 0):   # bit value the played (earlier) side has
                total = sum(1 for f in flags if f == want)
                ones = 0
                best = None
                for i, d in enumerate(dates):
                    if i and d != dates[i - 1]:
                        # split here: records before i are 'past'.
                        # errors = past records without the flag +
                        #          future records with it
                        err = (i - ones) + (total - ones)
                        if best is None or err < best[0]:
                            best = (err, i)
                    if flags[i] == want:
                        ones += 1
                if best is None:
                    continue
                err, i = best
                if min(i, n - i) < min_side or err > max_err:
                    continue
                by_split.setdefault(dates[i], []).append(
                    (off, bit, err, i, n - i))
    if log:
        for d in sorted(by_split):
            sup = by_split[d]
            log("  played-flag candidate: first unplayed date %s, %d "
                "byte/bit(s) agree (%s)"
                % (date_str(d), len(sup),
                   ", ".join("0x%02X.%d" % (o, b)
                              for (o, b, _e, _p, _f) in sup[:8])))
    if not by_split:
        if log:
            log("  no byte/bit splits the fixtures into played and "
                "unplayed (too few played matches, or the records are "
                "unreadable this session)")
        return None
    ranked = sorted(by_split.items(),
                    key=lambda kv: (-len(kv[1]),
                                    sum(x[2] for x in kv[1]), kv[0]))
    usable = []
    for d, sup in ranked:
        past = sup[0][3]
        if past >= 0.95 * n:
            if log:
                log("  candidate %s skipped: it marks %d of %d fixtures "
                    "as played - nearly the whole schedule, which no "
                    "live career is; a data pattern, not a played flag"
                    % (date_str(d), past, n))
            continue
        usable.append((d, sup))
    if not usable:
        if log:
            log("  every candidate marks nearly the whole schedule as "
                "played, so none is a played flag; the current date "
                "stays unknown (the whole season is shown - set Today "
                "by hand if needed)")
        return None
    d, sup = usable[0]
    if len(usable) > 1 and len(usable[1][1]) == len(sup):
        if log:
            log("  ambiguous: %s and %s have the same support (%d "
                "byte/bit(s)); not guessing"
                % (date_str(d), date_str(usable[1][0]), len(sup)))
        return None
    prev = max(x for x in dates if x < d)
    month_edge = prev // 100 != d // 100
    if month_edge and len(sup) < 2:
        if log:
            log("  rejected: a single byte/bit splits exactly on a month "
                "boundary; that can be a month field, not a played flag")
        return None
    if log:
        log("  played flag accepted: %d byte/bit(s) agree; everything "
            "before %s is played%s"
            % (len(sup), date_str(d),
               " (month boundary, but several bytes agree)"
               if month_edge else ""))
    return d


def analyse_fields(infos, log):
    """Log which record bytes differ between competitions (so a real
    competition field can be found in a later version)."""
    by = collections.defaultdict(list)
    for (key, lab) in infos:
        raw = _META.get(key)
        if raw:
            by[lab].append(raw)
    log("competition field analysis (distinct byte values per competition, "
        "bytes 0x08-0x13 and 0x1C-0x27):")
    for lab in sorted(by):
        raws = by[lab]
        parts = []
        for off in list(range(0x08, 0x14)) + list(range(0x1C, 0x28)):
            vals = sorted(set(r[off] for r in raws))
            if len(vals) <= 4:
                parts.append("%02X:%s" % (off, "/".join("%02x" % v
                                                         for v in vals)))
        log("  %s (%d): %s" % (lab, len(raws), " ".join(parts)))


def _push_plan(cur, want):
    """Decide how to mirror the pending queue into the live code cave.
    The game scans the cave WHILE it sims, so the mirror must never
    leave the cave empty or half-written: "noop" when the same fixes
    are already there (order is irrelevant to the hook's scan),
    "append" when consumed fixes only need replacements added after the
    live ones (entries written first, count bumped last), "rewrite"
    (one single write of count+entries) only when fixes must be
    removed."""
    cur = [tuple(e) for e in cur]
    want = [tuple(e) for e in want]
    if sorted(cur) == sorted(want):
        return ("noop",)
    rest = list(cur)
    add = []
    for e in want:
        if e in rest:
            rest.remove(e)
        else:
            add.append(e)
    if add and not rest:
        return ("append", add)
    return ("rewrite", want)


def queue_after_consume(pending, gone, max_entries=MAX_ENTRIES):
    """The game consumed the fixes `gone` (they left the code-cave queue).
    Remove them from the pending list (first match each); returns the new
    pending list and the cave window (its first max_entries entries, the
    ones the game should hold now). Pure helper, unit tested."""
    p = [tuple(e) for e in pending]
    for e in gone:
        e = tuple(e)
        if e in p:
            p.remove(e)
    return p, p[:max_entries]


def entries_after_delete(ents, i):
    """Queue entries after removing entry i (pure helper, unit tested)."""
    if not 0 <= i < len(ents):
        raise GameError("no such queue entry")
    return ents[:i] + ents[i + 1:]


# ---------------------------------------------------------------------------
# league -> club suggestions and queue persistence (pure helpers,
# unit tested; no game memory involved)
# ---------------------------------------------------------------------------
def league_team_labels(league_of, league, names):
    """Sorted 'Name (id N)' club-dropdown labels for one league.
    '(all)' lists every team that belongs to a league."""
    out = ["%s (id %d)" % ((names or {}).get(t, str(t)), t)
           for t, lg in (league_of or {}).items()
           if league == ALL_TXT or lg == league]
    out.sort(key=_fold)
    return out


def _queue_path():
    import os
    return os.path.join(_app_dir(), "matchfixer_queue.json")


def queue_file_save(ents, names, log):
    """Mirror the queue to matchfixer_queue.json next to the script, so the
    fixed matches survive closing the tool or the game. The team names are
    stored next to the ids so a later run can notice when an id moved."""
    import json
    out = []
    for (h, a, hg, ag) in ents:
        e = {"home": h, "away": a, "home_goals": hg, "away_goals": ag}
        if names:
            if h != WILDCARD and h in names:
                e["home_name"] = names[h]
            if a != WILDCARD and a in names:
                e["away_name"] = names[a]
        out.append(e)
    try:
        with open(_queue_path(), "w", encoding="utf-8") as f:
            json.dump({"version": 21, "entries": out}, f, indent=1)
    except Exception as e:
        log("could not save the queue to matchfixer_queue.json: %s" % e)


def queue_file_load(log):
    """Read the saved fixes from matchfixer_queue.json.
    Returns [(home, away, home_goals, away_goals, home_name, away_name)]."""
    import json
    try:
        with open(_queue_path(), "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return []
    out = []
    raw = d.get("entries") if isinstance(d, dict) else None
    for e in raw or []:
        try:
            h = int(e["home"]) & 0xFFFFFFFF
            a = int(e["away"]) & 0xFFFFFFFF
            hg = int(e["home_goals"])
            ag = int(e["away_goals"])
        except Exception:
            continue
        if not (0 <= hg <= 99 and 0 <= ag <= 99):
            continue
        out.append((h, a, hg, ag, e.get("home_name"), e.get("away_name")))
    return out


def queue_resolve_saved(saved, names, fcount, log):
    """Turn saved entries into (home, away, hg, ag) for the career that is
    running now. Team ids are stable within one career save; when an id
    now belongs to a different team (or no longer exists), the team is
    re-resolved by its saved name. Returns (entries, dropped_names)."""
    ents, dropped = [], []
    for (h, a, hg, ag, hn, an) in saved:
        ok = True
        for i, (tid, nm) in enumerate(((h, hn), (a, an))):
            if tid == WILDCARD or not nm or not names:
                continue
            cur = names.get(tid)
            if cur is not None and _fold(cur) == _fold(nm):
                continue  # same team as when the fix was saved
            b = best_team(match_teams(nm, names, fcount), fcount)
            if b is not None:
                log("saved fix: %r moved from id %d to id %d in this career"
                    % (nm, tid, b[0]))
                if i == 0:
                    h = b[0]
                else:
                    a = b[0]
            else:
                dropped.append(nm)
                ok = False
        if ok:
            ents.append((h, a, hg, ag))
    return ents, dropped


def queue_restore_entries(saved, cave, names, fcount, log):
    """Restore a saved queue without losing fixes beyond the cave window.
    The cave contains a 16-entry window. If its live entries match a
    contiguous slice of the saved list, the saved fixes before that window
    have been consumed and the remaining suffix is safe to restore. If there
    is no match, trust the live cave rather than replay stale saved fixes."""
    resolved, dropped = queue_resolve_saved(saved, names, fcount, log)
    live = [tuple(e) for e in cave]
    if live:
        for start in range(len(resolved)):
            if resolved[start:start + len(live)] == live:
                return resolved[start:start + MAX_FIXES], dropped, True
        return live, dropped, False
    return resolved[:MAX_FIXES], dropped, True


# ---------------------------------------------------------------------------
class _FakeMem:
    def __init__(self):
        self.mem = {}

    def put(self, addr, data):
        for i, b in enumerate(data):
            self.mem[addr + i] = b

    def read(self, addr, size):
        # unmapped bytes read as 0 (the fake world is sparse on purpose)
        return bytes(self.mem.get(addr + i, 0) for i in range(size))


def _synthetic_world():
    """Returns (read_fn, exe_base, exe_size, cal_data_addr) of a fake game."""
    fm = _FakeMem()
    EXE = 0x10000000
    holder = 0x20000000
    fm.put(EXE, bytes.fromhex("4C 0F 44 35") + struct.pack("<i", holder - (EXE + 8))
           + bytes.fromhex("41 8B 4E 08"))
    root = 0x21000000
    fm.put(holder, struct.pack("<Q", root))
    p_mid = 0x22000000
    fm.put(root + 0x10, struct.pack("<Q", p_mid))
    db_one = 0x23000000
    fm.put(p_mid + 0x390, struct.pack("<Q", db_one))
    t_mid = 0x24000000
    fm.put(db_one + 0xE8, struct.pack("<Q", t_mid))
    teams_tbl = 0x25000000
    fm.put(t_mid + 0x28, struct.pack("<Q", teams_tbl))

    rec_size = 0x100
    first = 0x26000000
    teams = [(241, b"FC Barcelona"), (243, b"Real Madrid"), (110839, b"SD Huesca")]
    fm.put(teams_tbl + TBL_FIRST_RECORD, struct.pack("<Q", first))
    fm.put(teams_tbl + TBL_RECORD_SIZE, struct.pack("<I", rec_size))
    fm.put(teams_tbl + TBL_WRITTEN, struct.pack("<H", len(teams) + 1))
    for i, (tid, name) in enumerate(teams):
        rec = bytearray(rec_size)
        struct.pack_into("<Q", rec, TEAMID_OFF, (tid - 1) << TEAMID_STARTBIT)
        rec[TEAMNAME_OFF:TEAMNAME_OFF + len(name)] = name
        fm.put(first + i * rec_size, bytes(rec))
    deleted = bytearray(rec_size)
    struct.pack_into("<Q", deleted, TEAMID_OFF, (999 - 1) << TEAMID_STARTBIT)
    deleted[TEAMNAME_OFF:TEAMNAME_OFF + 6] = b"XFCxxx"
    deleted[rec_size - 1] = 0x80
    fm.put(first + 3 * rec_size, bytes(deleted))

    # calendar capture data (as the cal cave would have written it)
    cal_data = 0x30000000
    cal_base_ptr = 0x31000000
    fm.put(cal_data, struct.pack("<Q", cal_base_ptr))
    fm.put(cal_data + 8, struct.pack("<I", 2))          # count
    fm.put(cal_data + 12, struct.pack("<II", 0, 1))     # fixture indices
    fm.put(cal_data + (CAL_SER_OFF - CAL_DATA_OFF),
           struct.pack("<Q", 7))                          # fire serial
    p1 = 0x32000000
    fm.put(cal_base_ptr + 0x18, struct.pack("<Q", p1))
    fl = 0x33000000
    fm.put(p1 + 0x60, struct.pack("<Q", fl))
    fixture_base = 0x34000000
    fm.put(fl + 0x30, struct.pack("<Q", fixture_base))
    sl_mid = 0x35000000
    fm.put(p1 + 0x88, struct.pack("<Q", sl_mid))
    standings = 0x36000000
    fm.put(sl_mid + 0x30, struct.pack("<Q", standings))
    # two fixture records: (20301213, home idx0, away idx1), (20301220, 1, 0)
    for i, (date, hi, ai) in enumerate([(20301213, 0, 1), (20301220, 1, 0)]):
        rec = bytearray(FIX_REC_SIZE)
        struct.pack_into("<I", rec, FIX_DATE_OFF, date)
        struct.pack_into("<H", rec, FIX_HOMEIDX_OFF, hi)
        struct.pack_into("<H", rec, FIX_AWAYIDX_OFF, ai)
        fm.put(fixture_base + i * FIX_REC_SIZE, bytes(rec))
    # standings records: idx0 -> 241, idx1 -> 110839 (and idx for 243)
    for i, tid in enumerate([241, 110839]):
        rec = bytearray(STAND_REC_SIZE)
        struct.pack_into("<I", rec, STAND_TEAMID_OFF, tid)
        fm.put(standings + i * STAND_REC_SIZE, bytes(rec))

    return fm.read, EXE, 0x1000, cal_data



class _SegMem:
    def __init__(self):
        self.segs = []

    def add(self, base, size):
        self.segs.append((base, bytearray(size)))
        return base

    def put(self, addr, data):
        for b, m in self.segs:
            if b <= addr and addr + len(data) <= b + len(m):
                m[addr - b:addr - b + len(data)] = data
                return
        raise AssertionError("put outside segments")

    def read(self, addr, size):
        for b, m in self.segs:
            if b <= addr and addr + size <= b + len(m):
                return bytes(m[addr - b:addr - b + size])
        raise GameError("read failed at 0x%X" % addr)

    def regions(self):
        return [(b, len(m)) for b, m in self.segs]


def _discovery_world(mode):
    """mode: 'bfs' (reachable from captured struct), 'scan' (not reachable),
    'runs' (scan + standings only found by team-id run heuristic)."""
    sm = _SegMem()
    sm.add(0x40000000, 0x100000)      # junk/struct area
    heap = sm.add(0x1A0000000, 0x400000)
    fixb = heap + 0x1000
    stb = heap + 0x20000
    fl = heap + 0x30000
    sl = heap + 0x30100
    p1 = heap + 0x30200
    names = {}
    tids = [241, 243, 110839, 1, 2, 3, 4, 5]
    for i, t in enumerate(tids):
        names[t] = "T%d" % t
        sm.put(stb + i * STAND_REC_SIZE + STAND_TEAMID_OFF, struct.pack("<I", t))
    fx = [(20201017, 0, 2), (20201024, 1, 3), (20201031, 4, 5), (20201107, 2, 0),
          (20201114, 3, 1), (20201121, 5, 4), (20201128, 0, 1), (20201205, 2, 3)]
    for i, (d, h, a) in enumerate(fx * 3):
        rec = bytearray(FIX_REC_SIZE)
        struct.pack_into("<I", rec, FIX_DATE_OFF, d + (i // 8) * 100)
        struct.pack_into("<H", rec, FIX_HOMEIDX_OFF, h)
        struct.pack_into("<H", rec, FIX_AWAYIDX_OFF, a)
        sm.put(fixb + i * FIX_REC_SIZE, bytes(rec))
    if mode != "runs":
        sm.put(fl + 0x30, struct.pack("<Q", fixb))
        sm.put(sl + 0x30, struct.pack("<Q", stb))
        sm.put(p1 + 0x60, struct.pack("<Q", fl))
        sm.put(p1 + 0x88, struct.pack("<Q", sl))
    else:
        sm.put(fl + 0x30, struct.pack("<Q", fixb))
    base = 0x40001000
    sm.put(base + 0x18, struct.pack("<Q", 0x100000000))
    if mode == "bfs":
        sm.put(base + 0x48, struct.pack("<Q", 0x40002000))
        sm.put(0x40002000 + 0x10, struct.pack("<Q", p1))
    else:
        sm.put(0x40003000, struct.pack("<Q", p1))   # global elsewhere
    return sm, base, [3, 4, 5, 6, 7, 9], names, fixb, stb

# ---------------------------------------------------------------------------
# Win32 layer (only touched on Windows)
# ---------------------------------------------------------------------------
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.windll.kernel32

    PROCESS_VM_OPERATION = 0x0008
    PROCESS_VM_READ = 0x0010
    PROCESS_VM_WRITE = 0x0020
    PROCESS_QUERY_INFORMATION = 0x0400
    OPEN_RIGHTS = (PROCESS_VM_OPERATION | PROCESS_VM_READ |
                   PROCESS_VM_WRITE | PROCESS_QUERY_INFORMATION)
    MEM_COMMIT = 0x1000
    MEM_RESERVE = 0x2000
    PAGE_EXECUTE_READWRITE = 0x40
    TH32CS_SNAPPROCESS = 0x00000002
    TH32CS_SNAPMODULE = 0x00000008
    TH32CS_SNAPMODULE32 = 0x00000010
    INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD),
                    ("cntUsage", wintypes.DWORD),
                    ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t),
                    ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD),
                    ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", ctypes.c_long),
                    ("dwFlags", wintypes.DWORD),
                    ("szExeFile", wintypes.WCHAR * 260)]

    class MODULEENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD),
                    ("th32ModuleID", wintypes.DWORD),
                    ("th32ProcessID", wintypes.DWORD),
                    ("GlblcntUsage", wintypes.DWORD),
                    ("ProccntUsage", wintypes.DWORD),
                    ("modBaseAddr", ctypes.c_size_t),
                    ("modBaseSize", wintypes.DWORD),
                    ("hModule", ctypes.c_size_t),
                    ("szModule", wintypes.WCHAR * 256),
                    ("szExePath", wintypes.WCHAR * 260)]

    class MBI(ctypes.Structure):
        _fields_ = [("BaseAddress", ctypes.c_void_p),
                    ("AllocationBase", ctypes.c_void_p),
                    ("AllocationProtect", wintypes.DWORD),
                    ("PartitionId", wintypes.WORD),
                    ("RegionSize", ctypes.c_size_t),
                    ("State", wintypes.DWORD),
                    ("Protect", wintypes.DWORD),
                    ("Type", wintypes.DWORD)]

    k32.VirtualQueryEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p,
                                   ctypes.c_void_p, ctypes.c_size_t]
    k32.VirtualQueryEx.restype = ctypes.c_size_t
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.ReadProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p,
                                      ctypes.c_void_p, ctypes.c_size_t,
                                      ctypes.POINTER(ctypes.c_size_t)]
    k32.WriteProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p,
                                       ctypes.c_void_p, ctypes.c_size_t,
                                       ctypes.POINTER(ctypes.c_size_t)]
    k32.VirtualAllocEx.restype = ctypes.c_void_p
    k32.VirtualAllocEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p,
                                   ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
    k32.VirtualProtectEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p,
                                     ctypes.c_size_t, wintypes.DWORD,
                                     ctypes.POINTER(wintypes.DWORD)]
    k32.FlushInstructionCache.argtypes = [wintypes.HANDLE,
                                          ctypes.c_void_p,
                                          ctypes.c_size_t]

    def find_pid(name):
        snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if snap == INVALID_HANDLE_VALUE:
            raise GameError("cannot list processes")
        try:
            pe = PROCESSENTRY32W()
            pe.dwSize = ctypes.sizeof(PROCESSENTRY32W)
            ok = k32.Process32FirstW(snap, ctypes.byref(pe))
            while ok:
                if pe.szExeFile.lower() == name.lower():
                    return pe.th32ProcessID
                ok = k32.Process32NextW(snap, ctypes.byref(pe))
            raise GameError("%s is not running" % name)
        finally:
            k32.CloseHandle(snap)

    def find_module(pid, name):
        snap = k32.CreateToolhelp32Snapshot(
            TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid)
        if snap == INVALID_HANDLE_VALUE:
            raise GameError("cannot list modules")
        try:
            me = MODULEENTRY32W()
            me.dwSize = ctypes.sizeof(MODULEENTRY32W)
            ok = k32.Module32FirstW(snap, ctypes.byref(me))
            while ok:
                if me.szModule.lower() == name.lower():
                    return me.modBaseAddr, me.modBaseSize
                ok = k32.Module32NextW(snap, ctypes.byref(me))
            raise GameError(
                "%s not loaded yet (start the game fully and retry)" % name)
        finally:
            k32.CloseHandle(snap)

    class Game:
        def __init__(self):
            self.handle = None
            self.pid = None
            self.hook_addr = None
            self.cave_addr = None
            self.original = None
            self.hooked = False
            self.cal_hook_addr = None
            self.cal_cave_addr = None
            self.cal_original = None
            self.cal_hooked = False
            self.team_names = {}
            self.loaded_from_cache = False
            self.cached_today = None

        def open(self):
            if self.handle:
                try:
                    k32.CloseHandle(self.handle)
                except Exception:
                    pass
                self.handle = None
            pid = find_pid(GAME_PROC)
            h = k32.OpenProcess(OPEN_RIGHTS, False, pid)
            if not h:
                raise GameError(
                    "cannot open %s (access denied). Run this tool as "
                    "administrator." % GAME_PROC)
            self.handle = h
            self.pid = pid
            _CACHE["cur_pid"] = pid
            return pid

        def read(self, addr, size):
            buf = (ctypes.c_char * size)()
            n = ctypes.c_size_t(0)
            if not k32.ReadProcessMemory(self.handle, ctypes.c_void_p(addr),
                                         buf, size, ctypes.byref(n)):
                raise GameError("read failed at 0x%X" % addr)
            return buf.raw[:n.value]

        def write(self, addr, data):
            n = ctypes.c_size_t(0)
            buf = (ctypes.c_char * len(data)).from_buffer_copy(data)
            if not k32.WriteProcessMemory(self.handle, ctypes.c_void_p(addr),
                                          buf, len(data), ctypes.byref(n)):
                raise GameError("write failed at 0x%X" % addr)

        def scan_aob(self, base, size, pattern):
            hits = []
            chunk = 1024 * 1024
            overlap = 64
            addr = base
            carry = b""
            while addr < base + size:
                want = min(chunk, base + size - addr)
                data = carry + self.read(addr, want)
                start = 0
                while True:
                    i = data.find(pattern, start)
                    if i < 0:
                        break
                    hits.append(addr - len(carry) + i)
                    start = i + 1
                carry = data[-overlap:]
                addr += want
            return hits

        def alloc_near(self, near, size):
            step = 0x10000
            span = 0x7FFF0000
            start = (near - span) & ~0xFFFF
            for addr in range(max(start, 0x10000), near, step):
                p = k32.VirtualAllocEx(self.handle, ctypes.c_void_p(addr),
                                       size, MEM_COMMIT | MEM_RESERVE,
                                       PAGE_EXECUTE_READWRITE)
                if p:
                    return p
            for addr in range((near + step) & ~0xFFFF, near + span, step):
                p = k32.VirtualAllocEx(self.handle, ctypes.c_void_p(addr),
                                       size, MEM_COMMIT | MEM_RESERVE,
                                       PAGE_EXECUTE_READWRITE)
                if p:
                    return p
            raise GameError("could not allocate memory near the hook site")

        def _install_hook(self, base, mod_size, aob, hook_len, blob,
                          ret_off, label, log):
            hits = self.scan_aob(base, mod_size, aob)
            if not hits and self._recover_orphaned_hook(
                    base, mod_size, aob, hook_len, blob, ret_off, label,
                    log):
                # an orphaned hook from a previous run was removed; the
                # original bytes are back, so the signature matches now
                hits = self.scan_aob(base, mod_size, aob)
            if not hits:
                raise GameError(
                    "%s: signature not found. The game version may not "
                    "match (tool was built for the final FIFA 21 update)."
                    % label)
            if len(hits) > 1:
                log("WARNING: %s: %d signature hits: %s. Using the first; if "
                    "something misbehaves, report the other addresses." %
                    (label, len(hits), ", ".join("0x%X" % h for h in hits)))
            hook_addr = hits[0]
            log("%s hook site: 0x%X" % (label, hook_addr))
            original = self.read(hook_addr, hook_len)
            cave_addr = self.alloc_near(hook_addr, len(blob))
            log("%s code cave: 0x%X" % (label, cave_addr))
            blob = bytearray(blob)
            struct.pack_into("<Q", blob, ret_off, hook_addr + hook_len)
            self.write(cave_addr, bytes(blob))
            rel = cave_addr - (hook_addr + 5)
            jmp = b"\xe9" + struct.pack("<i", rel) + b"\x90" * (hook_len - 5)
            old = wintypes.DWORD(0)
            k32.VirtualProtectEx(self.handle, ctypes.c_void_p(hook_addr),
                                 hook_len, PAGE_EXECUTE_READWRITE,
                                 ctypes.byref(old))
            self.write(hook_addr, jmp)
            k32.VirtualProtectEx(self.handle, ctypes.c_void_p(hook_addr),
                                 hook_len, old.value, ctypes.byref(old))
            k32.FlushInstructionCache(self.handle,
                                      ctypes.c_void_p(hook_addr), hook_len)
            return hook_addr, cave_addr, original

        def _hook_still_live(self, hook_addr, cave_addr, hook_len):
            """True when the recorded hook site is still patched and jumps
            to the cave this session allocated. False on read failure,
            e.g. the game was restarted and the address means nothing."""
            if not hook_addr or not cave_addr:
                return False
            try:
                b = self.read(hook_addr, hook_len)
            except GameError:
                return False
            if b[0] != 0xE9 or b[5:] != b"\x90" * (hook_len - 5):
                return False
            rel = struct.unpack_from("<i", b, 1)[0]
            return hook_addr + 5 + rel == cave_addr

        def _restore_site(self, addr, original, length, label, log):
            """Write the original bytes back over a hook site, flipping
            the page writable first (the code page is read-execute, so a
            plain write would silently fail) and flushing the
            instruction cache afterwards."""
            old = wintypes.DWORD(0)
            k32.VirtualProtectEx(self.handle, ctypes.c_void_p(addr),
                                 length, PAGE_EXECUTE_READWRITE,
                                 ctypes.byref(old))
            try:
                self.write(addr, original)
            finally:
                k32.VirtualProtectEx(self.handle, ctypes.c_void_p(addr),
                                     length, old.value, ctypes.byref(old))
            k32.FlushInstructionCache(self.handle, ctypes.c_void_p(addr),
                                      length)
            log("%s hook removed; original code restored at 0x%X"
                % (label, addr))

        def _recover_orphaned_hook(self, base, mod_size, aob, hook_len,
                                   blob, ret_off, label, log):
            """Find a hook a previous run of this tool left behind
            and remove it. Scans the module for the jmp+NOP footprint,
            then confirms the jump target is our cave (blob prefix, and
            the return qword pointing back at the site). The original
            bytes are the signature itself, which has no wildcards."""
            log("%s: signature not found; looking for a hook left behind "
                "by a previous run..." % label)
            found = False
            chunk = 1024 * 1024
            overlap = 64
            addr = base
            carry = b""
            seen = set()
            while addr < base + mod_size and not found:
                want = min(chunk, base + mod_size - addr)
                data = carry + self.read(addr, want)
                data_base = addr - len(carry)
                for site, target in find_orphan_jmps(data, data_base,
                                                     hook_len):
                    if site in seen or site < base:
                        continue
                    seen.add(site)
                    if base <= target < base + mod_size:
                        continue  # ordinary jump inside the module
                    try:
                        if self.read(target, 16) != blob[:16]:
                            continue
                        rets = [struct.unpack("<Q",
                                              self.read(target + ro, 8))[0]
                                for ro in [ret_off] +
                                LEGACY_RET_OFF.get(label, [])]
                    except GameError:
                        continue
                    if site + hook_len not in rets:
                        continue
                    log("%s: found an orphaned hook at 0x%X (cave 0x%X) "
                        "left by a previous run; removing it"
                        % (label, site, target))
                    self._restore_site(site, aob, hook_len, label, log)
                    found = True
                    break
                carry = data[-overlap:]
                addr += want
            if not found:
                log("%s: no orphaned hook found" % label)
            return found

        def enable_hooks(self, log):
            base, mod_size = find_module(find_pid(GAME_PROC), GAME_MODULE)
            log("module %s at 0x%X (size 0x%X)" % (GAME_MODULE, base, mod_size))
            mf_live = (self.hooked and
                       self._hook_still_live(self.hook_addr,
                                             self.cave_addr, HOOK_LEN))
            cal_live = (self.cal_hooked and
                        self._hook_still_live(self.cal_hook_addr,
                                              self.cal_cave_addr,
                                              CAL_HOOK_LEN))
            if mf_live and (cal_live or not self.cal_hooked):
                if getattr(self, "want_cal_hook", False) and \
                        not self.cal_hooked:
                    # the Calendar hook box was ticked after the
                    # tool was already attached; install just the
                    # calendar hook into the running game.
                    (self.cal_hook_addr, self.cal_cave_addr,
                     self.cal_original) = \
                        self._install_hook(base, mod_size, CAL_AOB,
                                           CAL_HOOK_LEN, CAL_BLOB,
                                           CAL_RET_OFF, "calendar", log)
                    self.cal_hooked = True
                    _cal_snap_reset()
                    log("calendar-capture hook enabled (added to the "
                        "running game, no restart needed)")
                else:
                    log("already attached and hooked in this game session; "
                        "Attach & Hook does nothing a second time")
                return
            if self.hooked or self.cal_hooked:
                log("cleaning up hook state left over from before "
                    "(game restarted or hooks removed)")
                if mf_live:
                    self._restore_site(self.hook_addr, self.original,
                                       HOOK_LEN, "matchfix", log)
                if cal_live:
                    self._restore_site(self.cal_hook_addr,
                                       self.cal_original, CAL_HOOK_LEN,
                                       "calendar", log)
                self.hooked = False
                self.cal_hooked = False
            (self.hook_addr, self.cave_addr, self.original) = \
                self._install_hook(base, mod_size, AOB_PATTERN, HOOK_LEN,
                                   CAVE_BLOB, CAVE_RET_OFF, "matchfix", log)
            self.hooked = True
            log("match-fix hook enabled")
            if getattr(self, "want_cal_hook", False):
                try:
                    (self.cal_hook_addr, self.cal_cave_addr,
                     self.cal_original) = \
                        self._install_hook(base, mod_size, CAL_AOB,
                                           CAL_HOOK_LEN, CAL_BLOB,
                                           CAL_RET_OFF, "calendar", log)
                    self.cal_hooked = True
                    _cal_snap_reset()
                    log("calendar-capture hook enabled")
                except GameError as e:
                    log("WARNING: calendar capture unavailable: %s" % e)
                    log("(Load fixtures needs the calendar hook now; "
                        "match fixing itself does not use it)")
            else:
                log("calendar-capture hook not installed (Load fixtures "
                    "needs it: tick the Calendar hook box and click "
                    "Attach & Hook to add it)")

        def load_team_names(self, log):
            pid = find_pid(GAME_PROC)
            exe_base, exe_size = find_module(pid, GAME_PROC)
            _EXE["base"], _EXE["size"] = exe_base, exe_size
            self.team_names = read_team_names(self.read, exe_base, exe_size, log)
            return self.team_names

        def regions(self):
            """Readable committed non-image memory regions (base, size)."""
            out = []
            addr = 0x10000
            mbi = MBI()
            while addr < 0x7FFFFFFF0000:
                if not k32.VirtualQueryEx(self.handle, ctypes.c_void_p(addr),
                                          ctypes.byref(mbi),
                                          ctypes.sizeof(mbi)):
                    break
                size = mbi.RegionSize
                base = mbi.BaseAddress or addr
                prot = mbi.Protect
                if (mbi.State == 0x1000 and not prot & 0x101
                        and mbi.Type != 0x1000000 and size < 0x40000000):
                    out.append((base, size))
                nxt = base + size
                if nxt <= addr:
                    break
                addr = nxt
            return out

        def load_fixtures(self, log):
            if not self.team_names:
                try:
                    self.load_team_names(log)
                except Exception as e:
                    log("team names not loaded: %s" % e)
            if not _CACHE.get("fix") and self.pid:
                _disk_cache_load(self.pid, log)
            # the calendar capture is optional. The loader is built
            # for the career main screen and reads the fixture list
            # straight from memory; a live capture is only a shortcut.
            cal_addr = (self.cal_cave_addr + CAL_DATA_OFF
                        if self.cal_hooked else None)
            self.loaded_from_cache = False
            self.cached_today = None
            has_capture = bool(_CAL_SNAP["count"])
            if cal_addr is not None and not has_capture:
                try:
                    _bp = _u64(self.read(cal_addr, 8))
                    _cnt = _u32(self.read(cal_addr + 8, 4))
                    has_capture = bool(_bp) and _plausible_ptr(_bp) \
                        and not (_cnt & 0x80000000)
                except GameError:
                    has_capture = False
            if not has_capture:
                cached = _fixtures_cache_load(self.team_names, log)
                if cached is not None and not _fixtures_cache_ok(
                        self, cached[0],
                        _fixtures_cache_career_fp(), log):
                    cached = None
                if cached is not None:
                    self.loaded_from_cache = True
                    self.cached_today = cached[1]
                    log("loaded %d fixtures from the career cache - no "
                        "day simmed (the cache was checked against the "
                        "career loaded in the game). Sim one day and "
                        "click Load fixtures again for a fresh list."
                        % len(cached[0]))
                    return cached[0]
            if cal_addr is None:
                log("no calendar hook installed; Load fixtures will say "
                    "what to do (tick the Calendar hook box and Attach)")
            try:
                d = self.read_diag()
                if d is None:
                    log("hook counters: diagnostics area unreadable")
                else:
                    log("hook counters before load: calls=%d, applied=%d, "
                        "captures held by the tool=%d"
                        % (d[0], d[1], len(_CAPTURES)))
            except Exception as e:
                log("hook counters: could not read (%s)" % e)
            try:
                out = read_fixtures(self.read, cal_addr, log,
                                    regions=self.regions(),
                                    names=self.team_names)
            except LoadCancelled:
                raise
            except GameError as e:
                # A live refresh needs a usable calendar capture;
                # without one, show the cached list for this career
                # instead of failing.
                cached = _fixtures_cache_load(self.team_names, log)
                if cached is not None and not _fixtures_cache_ok(
                        self, cached[0],
                        _fixtures_cache_career_fp(), log):
                    cached = None
                if cached is None:
                    raise
                self.loaded_from_cache = True
                self.cached_today = cached[1]
                log("live refresh failed: %s" % e)
                log("showing the %d cached fixtures instead. To "
                    "refresh the list: sim one day in the career, "
                    "stay on the career main screen, then click Load "
                    "fixtures again." % len(cached[0]))
                return cached[0]
            if self.pid:
                _disk_cache_save(self.pid, log)
            return out

        def disable_hooks(self, log=None):
            def _noop(*_a):
                pass
            say = log or _noop
            if self.hooked and self.original and self.hook_addr:
                self._restore_site(self.hook_addr, self.original,
                                   HOOK_LEN, "matchfix", say)
            self.hooked = False
            if self.cal_hooked and self.cal_original and self.cal_hook_addr:
                self._restore_site(self.cal_hook_addr, self.cal_original,
                                   CAL_HOOK_LEN, "calendar", say)
            self.cal_hooked = False

        def _arr(self):
            return self.cave_addr + CAVE_ARR_OFF

        def read_entries(self):
            cnt = struct.unpack("<I", self.read(self._arr(), 4))[0]
            cnt = min(cnt, MAX_ENTRIES)
            raw = self.read(self._arr() + 4, cnt * ENTRY_SIZE)
            return [struct.unpack_from("<IIII", raw, i * ENTRY_SIZE)
                    for i in range(cnt)]

        def add_entry(self, home, away, hg, ag):
            cnt = struct.unpack("<I", self.read(self._arr(), 4))[0]
            if cnt >= MAX_ENTRIES:
                raise GameError("list is full (16 matches)")
            self.write(self._arr() + 4 + cnt * ENTRY_SIZE,
                       struct.pack("<IIII", home, away, hg, ag))
            self.write(self._arr(), struct.pack("<I", cnt + 1))

        def delete_entry(self, index):
            ents = self.read_entries()
            keep = entries_after_delete(ents, index)
            raw = b"".join(struct.pack("<IIII", *e) for e in keep)
            if raw:
                self.write(self._arr() + 4, raw)
            self.write(self._arr(), struct.pack("<I", len(keep)))

        def clear_entries(self):
            self.write(self._arr(), struct.pack("<I", 0))

        def disarm_cave(self):
            """Empty the in-game queue with one aligned dword write
            (atomic on x86-64). The hook sees count 0 and applies nothing
            until the tool re-arms it; the tool keeps its own list."""
            self.write(self._arr(), struct.pack("<I", 0))

        def read_diag(self):
            """Read the diagnostics area; None if the cave has no valid one.
            Returns (calls, matches, widx, last_struct, slots) where each
            slot is (seq, flags, home, away, pre_dword, post_dword, hg, ag).
            """
            hdr = self.read(self.cave_addr + CAVE_DIAG_OFF, 32)
            magic, calls, matches, widx, last_r13, _slot_ptr = \
                struct.unpack("<IIIIQQ", hdr)
            if magic != DIAG_MAGIC:
                return None
            raw = self.read(self.cave_addr + CAVE_DIAG_OFF + 32,
                            RING_SLOTS * RING_ENT)
            slots = [struct.unpack_from("<8I", raw, i * RING_ENT)
                     for i in range(RING_SLOTS)]
            return calls, matches, widx, last_r13, slots

        def close(self, log=None):
            if self.handle:
                try:
                    self.disable_hooks(log=log)
                except Exception as e:
                    if log:
                        log("WARNING: could not remove the hooks on "
                            "exit: %s. The game still has patched code; "
                            "restart it before re-attaching." % e)
                k32.CloseHandle(self.handle)
                self.handle = None


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------
def run_ui():
    import queue
    import tkinter as tk
    from tkinter import scrolledtext, messagebox, ttk

    game = Game() if sys.platform == "win32" else None
    fixtures = []  # shown rows [(date_int, home_id, away_id)]
    all_fixtures = []  # everything loaded
    info = {}  # fixture -> (competition label, set of league names)
    fcount = {}  # team id -> number of loaded fixtures it plays in
    cur = {"date": None, "how": "unknown"}
    all_league_names = []
    league_of = {}  # team id -> league name (from build_leagues)

    root = tk.Tk()
    root.title("FIFA 21 Match Fixer v1.0")

    status = tk.StringVar(value="Not attached")

    import os
    log_path = os.path.join(_app_dir(), "matchfixer_log.txt")
    try:
        open(log_path, "w", encoding="utf-8").close()
    except Exception:
        log_path = None

    # loads run on a worker thread. log() is called from BOTH
    # threads, so the file is written first (flushed per line, under a
    # lock - a hang or crash always leaves the full log on disk) and the
    # on-screen text is appended by the GUI thread from _uiq.
    _uiq = queue.Queue()
    _log_lock = threading.Lock()

    def log(msg):
        if log_path:
            try:
                with _log_lock:
                    with open(log_path, "a", encoding="utf-8") as f:
                        f.write(msg + "\n")
                        f.flush()
            except Exception:
                pass
        _uiq.put(("log", msg))

    def _drain_ui():
        """GUI thread: apply everything the worker posted."""
        try:
            while True:
                item = _uiq.get_nowait()
                try:
                    if item[0] == "log":
                        txt.configure(state="normal")
                        txt.insert("end", item[1] + "\n")
                        txt.see("end")
                        txt.configure(state="disabled")
                    elif item[0] == "progress":
                        on_progress(item[1], item[2])
                    elif item[0] == "load_done":
                        _finish_load(item[1], item[2])
                except Exception:
                    pass  # never let one bad item kill the pump
        except queue.Empty:
            pass
        root.after(60, _drain_ui)

    def copy_log():
        root.clipboard_clear()
        root.clipboard_append(txt.get("1.0", "end"))
        root.update()
        messagebox.showinfo("FIFA 21 Match Fixer",
                            "Log copied. Paste it in WhatsApp.\n"
                            "(Also saved in %s)" % log_path)

    def err(prefix, e):
        log("%s: %s" % (prefix, e))
        messagebox.showerror("FIFA 21 Match Fixer", "%s: %s" % (prefix, e))

    def team_label(tid):
        if tid == WILDCARD:
            return "ANY"
        name = game.team_names.get(tid) if game else None
        return name if name else str(tid)

    prev_entries = []
    pending = []  # every queued fix (up to MAX_FIXES); the code cave
                  # holds the first MAX_ENTRIES and is refilled as the
                  # game consumes them
    diag_state = {"seq": 0, "warned": False}

    def diag_label(t):
        if t == WILDCARD:
            return "ANY"
        nm = game.team_names.get(t) if game else None
        return "%s (%d)" % (nm, t) if nm else str(t)

    def diag_line(n, s, ents):
        _seq, flags, h, a, pre, post, hg, ag = s
        parts = ["hook call #%d: home=%s away=%s"
                 % (n, diag_label(h), diag_label(a))]
        parts.append("queue=on" if flags & 2 else "queue=off")
        parts.append("adj=%d/%d" % (pre, post))
        if flags & 4:
            parts.append("<- REJECTED: no valid match record pointer; "
                         "the hook touched nothing in the game")
        if flags & 16:
            parts.append("<- REJECTED: not a simulated match (implausible "
                         "team ids); the queue was not even scanned")
        if flags & 8:
            parts.append("<- score write BLOCKED (bad target pointer); "
                         "the fix is still queued")
        if (h == 0 or a == 0) and not (flags & 0x14):
            parts.append("<- impossible team id 0: the hook fired OUTSIDE "
                         "a simulated match")
        if flags & 1:
            parts.append("APPLIED %d:%d" % (hg, ag))
        elif ents:
            hit = [e for e in ents
                   if e[0] in (h, WILDCARD) and e[1] in (a, WILDCARD)]
            if not hit:
                swapped = [e for e in ents if e[0] == a and e[1] == h]
                if swapped:
                    parts.append(
                        "<- no queued entry matches; a queued entry has "
                        "these two teams SWAPPED (home<->away)")
                else:
                    parts.append(
                        "<- no queued entry matches this pair (queued: %s)"
                        % ", ".join("%s vs %s" % (diag_label(e[0]),
                                                 diag_label(e[1]))
                                    for e in ents[:4]))
        return " ".join(parts)

    def poll_diag():
        try:
            if not (game and game.hooked):
                return  # (pause_state is handled in poll_queue)
            d = game.read_diag()
            if d is None:
                if not diag_state["warned"]:
                    diag_state["warned"] = True
                    log("hook diagnostics unavailable (bad magic in cave)")
                return
            calls, matches, widx, last_r13, slots = d
            last = diag_state["seq"]
            if calls <= last:
                return
            if calls - last > RING_SLOTS:
                log("(hook ring wrapped: %d calls since last poll, only "
                    "the newest %d shown)" % (calls - last, RING_SLOTS))
            try:
                ents = game.read_entries()
            except Exception:
                ents = []
            by_seq = {}
            for s in slots:
                if s[0] != 0 and s[0] not in by_seq:
                    by_seq[s[0]] = s
            saw_outside = False
            for n in range(max(last + 1, calls - RING_SLOTS + 1),
                           calls + 1):
                s = by_seq.get(n)
                if s:
                    if s[2] and s[3]:
                        # the ring ids anchor the fixture list even
                        # when the match record itself cannot be captured
                        _HOOK_PAIRS.add((s[2], s[3]))
                    if not (s[1] & 0x1F) and not ents:
                        # stay quiet, except the first few calls so
                        # the log proves the hook fires
                        if diag_state.get("quiet_n", 0) < 5:
                            diag_state["quiet_n"] = \
                                diag_state.get("quiet_n", 0) + 1
                            log(diag_line(n, s, ents) + " (no fix queued)")
                        continue
                    log(diag_line(n, s, ents))
                    if ents and (s[1] & 2) and not (s[1] & 0x1D) \
                            and s[2] and s[3] \
                            and any(e[0] in (s[2], WILDCARD)
                                    and e[1] in (s[3], WILDCARD)
                                    for e in ents):
                        log("WARNING: %s vs %s had a queued fix but the "
                            "game simmed past it WITHOUT applying it "
                            "The result stands. The fix is still "
                            "queued and "
                            "would fire if the same pairing is simmed "
                            "again - delete it if you no longer want it."
                            % (diag_label(s[2]), diag_label(s[3])))
                    if s[2] == 0 or s[3] == 0:
                        saw_outside = True
                        if s[1] & 1:
                            log("WARNING: a score was APPLIED by a hook call "
                                "with an impossible team id 0 - that call was "
                                "not a simulated match, so the score may have "
                                "been written into the wrong structure. This "
                                "can crash the game. Use the pause checkbox.")
            if saw_outside and not diag_state.get("outside_warned"):
                diag_state["outside_warned"] = True
                log("NOTE: the hook saw calls that were not simulated "
                    "matches (that is the game resolving a match you PLAYED "
                    "yourself). The hook rejects those calls before they "
                    "can touch game memory - the REJECTED lines above show "
                    "which check fired. If the game still crashes on such "
                    "a match, send this log.")
            newest = by_seq.get(calls)
            if newest and newest[2] and newest[3] and not (newest[1] & 0x14):
                if calls - last > 1:
                    log("(%d hook calls arrived within one poll; only the "
                        "newest has a record pointer to capture)"
                        % (calls - last))
                capture_hook_record(calls, newest, last_r13)
            elif newest and diag_state.get("skipcap_n", 0) < 5:
                diag_state["skipcap_n"] = diag_state.get("skipcap_n", 0) + 1
                log("hook call #%d not captured: ring flags=0x%X ids=%d/%d "
                    "(rejected or not a simulated match)"
                    % (calls, newest[1], newest[2], newest[3]))
            diag_state["seq"] = calls
        except Exception as e:
            if not diag_state.get("err_logged"):
                diag_state["err_logged"] = True
                log("hook diagnostics error (shown once): %r" % (e,))

    def poll_cal_snapshot():
        """Keep _CAL_SNAP fresh: the calendar hook overwrites its cave
        on every call and empty calls wipe good captures, so grab every
        valid capture the moment it appears."""
        try:
            if game and game.hooked \
                    and getattr(game, "cal_hooked", False):
                _cal_snap_update(game.read,
                                 game.cal_cave_addr + CAL_DATA_OFF, log)
        except Exception:
            pass

    def capture_hook_record(seq, s, last_r13):
        """Keep a validated copy of the memory around the match
        record the hook just saw - the fixture list is learned from
        these records."""
        if seq == diag_state.get("cap_seq"):
            return
        fc = diag_state.setdefault("fastcaps", {})
        if seq in fc:
            c, why = fc.pop(seq)
            src = "fast poll"
        else:
            c, why = _capture_try(game.read, last_r13, s[2], s[3], s[4],
                                  s[5])
            src = "slow poll"
        if len(fc) > 64:
            fc.clear()
        if not c:
            if diag_state.get("capfail_seq") != seq:
                diag_state["capfail_seq"] = seq
                log("hook call #%d (%s vs %s) seen but the match record at "
                    "0x%X could not be captured [%s]: %s. It will be "
                    "retried on the next call"
                    % (seq, diag_label(s[2]), diag_label(s[3]),
                       last_r13 or 0, src, why))
            return
        diag_state["cap_seq"] = seq
        c["seq"] = seq
        for i, x in enumerate(_CAPTURES):
            if x["r13"] == c["r13"]:
                _CAPTURES[i] = c
                break
        else:
            _CAPTURES.append(c)
        del _CAPTURES[:-MAX_CAPTURES]
        log("match record captured at 0x%X (%s vs %s)%s"
            % (c["r13"], diag_label(s[2]), diag_label(s[3]),
               ("" if c["fresh"] else " (the record changed since the "
                "hook call; kept, marked stale; pre/post now %08X/%08X, "
                "hook saw %08X/%08X)" % c["pre_post"])
               + c.get("note", "")))

    def on_dump_record():
        """Print the captured match record and the learned fields,
        for sending back in the log."""
        if not _CAPTURES:
            log("no match record captured yet: sim any one match in the "
                "game with Attach & Hook on, then click this again")
            return
        c = _CAPTURES[-1]
        log("match record of %s vs %s at 0x%X (hook call #%d%s):"
            % (diag_label(c["home"]), diag_label(c["away"]), c["r13"],
               c.get("seq", 0), "" if c["fresh"] else ", STALE"))
        log("  home id %d at +0x134, away id %d at +0x138 (the dwords "
            "the hook itself reads)" % (c["home"], c["away"]))
        log("  window dump (offsets from 0x%X = r13-0x200; r13 itself "
            "is at +0x200):" % (c["r13"] - CAP_BACK))
        _qwords(c["win"], c["r13"] - CAP_BACK, log, len(c["win"]))
        dats = _date_offsets_in(c["win"])
        log("  date field candidate(s): %s"
            % (", ".join("+0x%X = %s"
                         % (o, date_str(_u32(c["win"], CAP_BACK + o)))
                         for o in dats) or "none"))
        if len(_CAPTURES) > 1:
            consts = _const_qwords(_CAPTURES)
            log("  qwords constant across all %d captures: %s"
                % (len(_CAPTURES),
                   ", ".join("+0x%X = 0x%X" % (o, v)
                              for o, v in consts[:12]) or "none"))

    pause_state = {"paused": False}

    def set_paused(on):
        """Pause/resume fixing. The queue stays armed while paused, so
        fixes for OTHER simulated matches still apply, and the hook
        skips the match you play yourself. Used before playing a match
        yourself."""
        on = bool(on)
        if pause_state["paused"] == on:
            return
        pause_state["paused"] = on
        if not (game and game.hooked):
            return
        try:
            # Pause does not empty the in-game queue, so fixes for
            # OTHER simulated matches still apply while you play your
            # own. The hook itself rejects the call the game makes when
            # your played match resolves, so it never writes a score
            # there.
            if on:
                log("pause ON: the queue stays armed, so fixes for other "
                    "simulated matches still apply while you play. The "
                    "hook skips your own played match.")
            else:
                log("pause OFF")
        except Exception as e:
            log("could not change the pause state: %s" % e)

    def push_to_cave():
        """Mirror pending[:MAX_ENTRIES] into the code cave. The cave is a
        16-entry window on the (up to MAX_FIXES) pending fixes; the hook
        machine code and its data layout are unchanged. v1.3: the old
        clear+rewrite emptied the cave for a moment, and matches simmed
        in that moment (busy sim days fire several per second) scanned
        an empty queue and silently skipped their queued fix. Now the
        mirror is a no-op when the same fixes are already there and
        otherwise writes without ever clearing the live queue."""
        want = [tuple(e) for e in pending[:MAX_ENTRIES]]
        plan = _push_plan(game.read_entries(), want)
        if plan[0] == "noop":
            return
        if plan[0] == "append":
            base = len(want) - len(plan[1])
            for i, e in enumerate(plan[1]):
                game.write(game._arr() + 4 + (base + i) * ENTRY_SIZE,
                           struct.pack("<IIII", *e))
            game.write(game._arr(), struct.pack("<I", len(want)))
            return
        game.write(game._arr(), struct.pack("<I", len(want)) + b"".join(
            struct.pack("<IIII", *e) for e in want))

    def poll_queue():
        try:
            if game and game.hooked:
                cur = game.read_entries()
                gone = list(prev_entries)
                for e in cur:
                    if e in gone:
                        gone.remove(e)
                if gone:
                    for (h, a, hg, ag) in gone:
                        log("HOOK MATCHED: %s vs %s -> %d:%d was consumed by "
                            "the game (entry left the queue)"
                            % (team_label(h), team_label(a), hg, ag))
                    p_new, window = queue_after_consume(pending, gone)
                    moved = max(0, len(window) - len(cur))
                    pending[:] = p_new
                    push_to_cave()
                    if moved:
                        log("queue refilled from the saved list: %d waiting "
                            "fix(es) moved into the game queue (%d still "
                            "waiting)"
                            % (moved, max(0, len(pending) - MAX_ENTRIES)))
                if gone or cur != prev_entries:
                    refresh_queue()
                    queue_file_save(pending, game.team_names, log)
        except Exception:
            pass
        poll_diag()
        poll_cal_snapshot()
        try:
            root.after(1000, poll_queue)
        except Exception:
            pass

    def fast_poll():
        """The match record is a per-match object that can be reused
        or freed within a second, so grab the record window as soon as
        the hook call counter moves (10x per second, header + ring only)."""
        try:
            if game and game.hooked:
                d = game.read_diag()
                if d is not None:
                    calls, _m, _w, last_r13, slots = d
                    if calls < diag_state.get("fast_seen", 0):
                        diag_state["fast_seen"] = 0
                    if calls > diag_state.get("fast_seen", 0):
                        diag_state["fast_seen"] = calls
                        for sl in slots:
                            if sl[0] == calls:
                                if sl[1] & 0x14 or not (sl[2] and sl[3]):
                                    break
                                diag_state.setdefault("fastcaps", {})[
                                    calls] = _capture_try(
                                        game.read, last_r13, sl[2], sl[3],
                                        sl[4], sl[5])
                                break
        except Exception as e:
            if not diag_state.get("fast_err"):
                diag_state["fast_err"] = True
                log("fast capture poll error (shown once): %r" % (e,))
        try:
            root.after(100, fast_poll)
        except Exception:
            pass

    def refresh_queue():
        for queue_list in queue_views:
            queue_list.delete(0, "end")
        if not game or not game.hooked:
            return
        try:
            prev_entries[:] = game.read_entries()
            for i, (h, a, hg, ag) in enumerate(pending):
                tag = "" if i < MAX_ENTRIES else "   (waiting for a free slot)"
                line = "%s vs %s  ->  %d : %d%s" % (
                    team_label(h), team_label(a), hg, ag, tag)
                for queue_list in queue_views:
                    queue_list.insert("end", line)
        except Exception as e:
            log("could not refresh queue: %s" % e)
            err("Read failed", e)

    def refresh_fixtures():
        flst.delete(0, "end")
        for f in fixtures:
            d, h, a = f
            comp = info.get(f, ("", None))[0]
            flst.insert("end", "%s   [%s]   %s vs %s"
                        % (date_str(d), comp, team_label(h), team_label(a))
                        if comp else
                        "%s   %s vs %s"
                        % (date_str(d), team_label(h), team_label(a)))

    def parse_today(s):
        m = re.match(r"^\s*(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\s*$", s)
        if not m:
            return None
        d = int(m.group(3)) * 10000 + int(m.group(2)) * 100 + int(m.group(1))
        return d if _date_ok(d) else None

    SCOPE_CLUB = "this club only"
    SCOPE_COMPS = "its competitions too"

    def apply_filters(_evt=None):
        q = c_club.get().strip()
        comp = c_comp.get()
        lg = c_league.get()
        tid = None       # resolved club filter team id
        club_comps = None  # (own league labels, cup team set) or None
        if q:
            m = re.match(r"^(.*) \(id (\d+)\)\s*$", q)
            if m:
                tid = int(m.group(2))
            elif q.isdigit():
                tid = int(q)
            else:
                cands = match_teams(q, game.team_names if game else {},
                                    fcount)
                if not cands:
                    log("club filter: no team name contains %r" % q)
                    tid = -1  # matches nothing
                else:
                    tid = cands[0][0]
                    if len(cands) > 1:
                        log("club filter: %r -> %s (%d); also matches: %s "
                            "(pick one from the club dropdown to switch)"
                            % (q, cands[0][1], tid,
                               ", ".join("%s (%d)" % (n, t)
                                         for t, n, _s in cands[1:4])))
            if tid and tid > 0 and c_scope.get() == SCOPE_COMPS:
                if info:
                    club_comps = club_scope(info, tid)
                    log("club scope: %s keeps league(s) %s and cup/Europe "
                        "matches among %d teams; other leagues are hidden"
                        % (team_label(tid),
                           ", ".join(sorted(club_comps[0])) or "none",
                           len(club_comps[1])))
                else:
                    log("club scope: competition labels not available, "
                        "showing only matches of %s" % team_label(tid))
        # dropdowns: only what is relevant to the selected club
        if club_comps is not None and info:
            comp_vals = sorted(club_comps[0]) + (
                [CUP_LABEL] if len(club_comps[1]) > 1 else [])
            lg_vals = sorted(club_comps[0])
        else:
            comp_vals = sorted(set(v[0] for v in info.values()))
            lg_vals = sorted(all_league_names)
        c_comp["values"] = [ALL_TXT] + comp_vals
        c_league["values"] = [ALL_TXT] + lg_vals
        if comp != ALL_TXT and comp not in comp_vals:
            c_comp.set(ALL_TXT)
            comp = ALL_TXT
        if lg != ALL_TXT and lg not in lg_vals:
            c_league.set(ALL_TXT)
            lg = ALL_TXT
        rows = []
        for f in all_fixtures:
            if cur["date"] and not show_past.get() and f[0] < cur["date"]:
                continue
            lab, lgs = info.get(f, ("", set()))
            if comp != ALL_TXT and lab != comp:
                continue
            if lg != ALL_TXT and lg not in lgs:
                continue
            if tid is not None:
                if tid == -1:
                    continue
                if club_comps is None:
                    if f[1] != tid and f[2] != tid:
                        continue
                elif not scope_keeps(f, lab, club_comps[0], club_comps[1]):
                    continue
            rows.append(f)
        rows.sort(key=lambda x: x[0])
        del fixtures[:]
        fixtures.extend(rows)
        refresh_fixtures()
        clubtxt = "none" if tid is None else (
            "none (no match)" if tid == -1 else
            "%s (%d), %s" % (team_label(tid), tid,
                             "own matches" if club_comps is None
                             else "its competitions"))
        log("showing %d of %d loaded fixtures (today=%s [%s]; competition=%s, "
            "league=%s, club=%s)"
            % (len(rows), len(all_fixtures),
               date_str(cur["date"]) if cur["date"] else "unknown",
               cur["how"], comp, lg, clubtxt))

    def on_set_today(_evt=None):
        v = parse_today(e_today.get())
        if v is None:
            if e_today.get().strip():
                messagebox.showwarning("FIFA 21 Match Fixer",
                                       "Type the date as DD/MM/YYYY.")
                return
            cur["date"], cur["how"] = None, "unknown"
        else:
            cur["date"], cur["how"] = v, "typed by you"
        apply_filters()

    def on_today_from_pick():
        sel = flst.curselection()
        if not sel:
            return
        d = fixtures[sel[0]][0]
        e_today.delete(0, "end")
        e_today.insert(0, date_str(d))
        cur["date"], cur["how"] = d, "set from the selected match"
        apply_filters()

    def on_swap_home_away():
        """Flip home/away on the whole loaded list. Only useful when
        the bit-field calibration guessed the field order backwards (no
        external ground truth exists to orient it), which shows as EVERY
        match having home and away the wrong way round."""
        if not all_fixtures:
            log("nothing loaded yet; click Load fixtures first")
            return
        all_fixtures[:] = [(d, a, h) for (d, h, a) in all_fixtures]
        for k in list(_META):
            _META[(k[0], k[2], k[1])] = _META.pop(k)
        setup_after_load()
        apply_filters()
        log("home/away SWAPPED on all %d loaded fixtures. Anything already "
            "queued keeps its old teams - delete and re-queue it from the "
            "list if it was added before the swap." % len(all_fixtures))

    def setup_after_load():
        fcount.clear()
        for _d, _h, _a in all_fixtures:
            fcount[_h] = fcount.get(_h, 0) + 1
            fcount[_a] = fcount.get(_a, 0) + 1
        cl, cnames = build_leagues(all_fixtures, game.team_names if game else {})
        league_of.clear()
        for _t, _c in cl.items():
            league_of[_t] = cnames[_c]
        info.clear()
        info.update(classify_fixtures(all_fixtures, cl, cnames))
        for ci, nm in enumerate(cnames):
            log("league cluster %d: %s (%d teams: %s)"
                % (ci, nm, sum(1 for v in cl.values() if v == ci),
                   ", ".join(team_label(t) for t, v in cl.items()
                             if v == ci)[:160]))
        if cnames:
            log("career competition(s) auto-detected from the game's "
                "memory: %s (nothing to type in - this works for any "
                "league)" % ", ".join(cnames))
        cnt = collections.Counter(v[0] for v in info.values())
        log("competition split: " + ", ".join("%s=%d" % kv
                                              for kv in sorted(cnt.items())))
        analyse_fields([(f, v[0]) for f, v in info.items()], log)
        comps = sorted(cnt)
        del all_league_names[:]
        all_league_names.extend(cnames)
        c_comp["values"] = [ALL_TXT] + comps
        c_comp.set(ALL_TXT)
        c_league["values"] = [ALL_TXT] + sorted(cnames)
        c_league.set(ALL_TXT)
        recs = [(f[0], _META[f]) for f in all_fixtures if f in _META]
        d = None
        how = "auto: played flag"
        if recs:
            log("current date: looking for a played flag in the fixture "
                "records")
            d = detect_played_bit(recs, log)
        if not d:
            # the date field of the last simulated match's record is
            # the current in-game date, straight from the match hook.
            d = capture_today()
            how = "auto: last simulated match"
        if d:
            cur["date"], cur["how"] = d, how
            e_today.delete(0, "end")
            e_today.insert(0, date_str(d))
            log("current date set to %s (%s - verify it); earlier "
                "fixtures are hidden (tick 'show past' to see them)"
                % (date_str(d), how))
        elif cur["date"]:
            log("no played flag found; keeping the current date: %s "
                "(%s)" % (date_str(cur["date"]), cur["how"]))
        else:
            # no played flag at all - the season may not have
            # started yet (nothing played). Start the list at the first
            # fixture date as a clearly labelled guess; this hides
            # nothing, exactly like an empty Today box.
            first = min(f[0] for f in all_fixtures)
            cur["date"] = first
            cur["how"] = "guess: no played matches found"
            e_today.delete(0, "end")
            e_today.insert(0, date_str(first))
            log("no played flag found: the current date could not be "
                "detected (the season may have just started, or the flag "
                "is unreadable this session). Starting the list at the "
                "first fixture date %s - VERIFY it: type today's in-game "
                "date (DD/MM/YYYY) in the Today box if it is wrong."
                % date_str(first))

    def restore_saved_queue():
        """Re-queue the fixes saved in matchfixer_queue.json after a fresh
        Attach & Hook. When the code cave still has entries (same game
        session), the cave is the truth and the file is re-mirrored."""
        try:
            cave = game.read_entries()
        except Exception as e:
            log("could not read the queue after hooking: %s" % e)
            return
        saved = queue_file_load(log)
        if cave:
            log("matchfixer_queue.json: %d saved fix(es) from a previous run"
                % len(saved))
            ents, dropped, kept_saved = queue_restore_entries(
                saved, cave, game.team_names, fcount, log)
            pending[:] = [tuple(e) for e in ents[:MAX_FIXES]]
            if kept_saved:
                queue_file_save(pending, game.team_names, log)
                log("restored %d remaining saved fix(es); the live game "
                    "queue confirms its first %d entries"
                    % (len(pending), len(cave)))
            else:
                log("the live game queue does not match the saved queue; "
                    "kept only the %d fixes still in the game to avoid "
                    "replaying stale saved fixes" % len(pending))
            refresh_queue()
            return
        if not saved:
            return
        log("matchfixer_queue.json: %d saved fix(es) from a previous run"
            % len(saved))
        ents, dropped, _kept_saved = queue_restore_entries(
            saved, [], game.team_names, fcount, log)
        if not game.team_names:
            log("WARNING: team names are not loaded, so the saved team ids "
                "could not be checked against this career; restoring them "
                "as they were saved")
        if len(ents) > MAX_FIXES:
            log("the saved file holds %d fixes; only the first %d are "
                "restored" % (len(ents), MAX_FIXES))
        pending[:] = [tuple(e) for e in ents[:MAX_FIXES]]
        n = 0
        try:
            push_to_cave()
            n = len(pending)
        except Exception as e:
            log("could not restore the saved fixes: %s" % e)
        if n:
            log("restored %d saved fix(es) - queued again, each still "
                "applies once%s" % (n,
                ("; the game holds the first %d, the rest refill "
                 "automatically" % MAX_ENTRIES) if n > MAX_ENTRIES else ""))
            log("NOTE: if you simmed matches while this tool was closed, "
                "a fix that was already applied cannot be detected; check "
                "the queue and delete anything you no longer want")
        for nm in dropped:
            log("saved fix for %r NOT restored: no such team in this "
                "career (re-add it by hand if you still want it)" % nm)
        try:
            queue_file_save(pending, game.team_names, log)
        except Exception:
            pass
        refresh_queue()

    def on_attach():
        try:
            pid = game.open()
            status.set("Attached to %s (pid %d)" % (GAME_PROC, pid))
            log("attached, pid %d" % pid)
            game.want_cal_hook = bool(cal_var.get())
            game.enable_hooks(log)
            status.set("Hook active - pick a match, set score, sim in game")
            log("hook diagnostics active: each simulated match logs a "
                "'hook call' line with the team ids the game actually "
                "passed to the hook")
            log("Load fixtures reads the fixture list through the "
                "Calendar hook (the slow memory search is gone). Sim one "
                "day after attaching, then click Load fixtures - the "
                "Calendar screen is not needed")
            try:
                game.load_team_names(log)
            except Exception as e:
                log("team names not loaded: %s" % e)
            try:
                _layout_invalidate(log)
            except Exception as e:
                log("saved layout check failed: %s" % e)
            restore_saved_queue()
            refresh_queue()
        except Exception as e:
            err("Attach failed", e)

    def on_disable():
        try:
            game.disable_hooks(log)
            status.set("Hooks disabled (original code restored)")
            log("hooks disabled")
        except Exception as e:
            err("Disable failed", e)

    load_state = {"busy": False, "last": 0.0}

    def on_progress(pct, msg):
        # GUI thread only (posted via _uiq); the event loop stays alive
        # during loads, so no root.update() pumping is needed.
        now = time.time()
        if pct < 100 and now - load_state["last"] < 0.1:
            return
        load_state["last"] = now
        pbar["value"] = pct
        plabel.configure(text="%d%%  %s" % (int(pct), msg))

    def on_load_fixtures():
        if not game or not game.hooked:
            messagebox.showwarning("FIFA 21 Match Fixer",
                                   "Attach and enable the hooks first.")
            return
        if load_state["busy"]:
            return
        load_state["busy"] = True
        _CANCEL.clear()
        _PROG["pct"] = 0.0
        _PROG["cb"] = lambda pct, msg: _uiq.put(("progress", pct, msg))
        btn_load.state(["disabled"])
        btn_cancel.state(["!disabled"])
        status.set("Loading fixtures... (Cancel stops it safely)")
        threading.Thread(target=_load_worker, name="fixture-load",
                         daemon=True).start()

    def _load_worker():
        """The whole load runs here, off the GUI thread."""
        try:
            progress(1, "starting")
            out = game.load_fixtures(log)
            _uiq.put(("load_done", out, None))
        except LoadCancelled as e:
            _uiq.put(("load_done", None, e))
        except Exception as e:
            _uiq.put(("load_done", None, e))

    def on_cancel_load():
        if not load_state["busy"]:
            return
        _CANCEL.set()
        btn_cancel.state(["disabled"])
        log("cancel requested: the load stops at the next checkpoint "
            "(a few seconds at most); nothing is changed")

    def _finish_load(out, exc):
        """GUI thread: a load worker reported back."""
        _PROG["cb"] = None
        load_state["busy"] = False
        btn_load.state(["!disabled"])
        btn_cancel.state(["disabled"])
        if exc is not None:
            if isinstance(exc, LoadCancelled):
                plabel.configure(text="cancelled")
                status.set("Load cancelled - nothing was changed")
                log("load cancelled; click Load fixtures to start over")
            else:
                plabel.configure(text="load failed")
                status.set("Load failed")
                err("Load fixtures failed", exc)
            return
        try:
            del fixtures[:]
            del all_fixtures[:]
            all_fixtures.extend(out)
            if getattr(game, "loaded_from_cache", False) \
                    and getattr(game, "cached_today", None):
                cur["date"] = game.cached_today
                cur["how"] = "career cache"
            on_progress(90, "classifying competitions, detecting date")
            setup_after_load()
            on_progress(97, "filtering")
            apply_filters()
            if not getattr(game, "loaded_from_cache", False):
                _fixtures_cache_save(all_fixtures, game.team_names,
                                     cur["date"], log,
                                     career_fp=_CAREER_FP)
            on_progress(100, "done: %d fixtures shown" % len(fixtures))
            status.set("Fixtures loaded - pick a match, set the score, "
                       "sim in game")
            if not fixtures:
                log("no upcoming fixtures matched (check the Today date)")
        except Exception as e:
            plabel.configure(text="load failed")
            err("Load fixtures failed", e)

    def on_fixture_pick(_evt=None):
        sel = flst.curselection()
        if not sel:
            return
        _d, h, a = fixtures[sel[0]]
        log("picked %s: %s (%s) vs %s (%s)"
            % (date_str(_d) if _d else "-", team_label(h), h,
               team_label(a), a))
        e_home.delete(0, "end")
        e_home.insert(0, "ANY" if h == WILDCARD else team_label(h))
        e_away.delete(0, "end")
        e_away.insert(0, "ANY" if a == WILDCARD else team_label(a))

    def update_club_values(_evt=None):
        if _evt is not None and _evt.keysym in (
                "Return", "Escape", "Tab", "Up", "Down", "Left", "Right"):
            return
        if not game:
            c_club["values"] = []
            return
        q = c_club.get().strip()
        lg = c_league.get()
        if not q:
            if lg != ALL_TXT and league_of:
                c_club["values"] = league_team_labels(
                    league_of, lg, game.team_names)[:60]
            else:
                c_club["values"] = ["%s (id %d)" % (n, t) for t, n in
                                    sorted(game.team_names.items(),
                                           key=lambda kv: _fold(kv[1]))[:60]]
            return
        if q.isdigit():
            c_club["values"] = []
            return
        if lg != ALL_TXT and league_of:
            base = {t: game.team_names.get(t, str(t))
                    for t, l2 in league_of.items() if l2 == lg}
        else:
            base = game.team_names
        cands = match_teams(q, base, fcount)
        c_club["values"] = ["%s (id %d)" % (n, t) for t, n, _s in cands[:40]]

    def on_league_pick(_evt=None):
        lg = c_league.get()
        if game and lg != ALL_TXT and league_of:
            vals = league_team_labels(league_of, lg, game.team_names)
            c_club["values"] = vals
            log("league %s: the club dropdown now lists its %d teams"
                % (lg, len(vals)))
        apply_filters()

    def on_find_team(_evt=None):
        q = c_club.get().strip()
        if all_fixtures:
            apply_filters()
            return
        flst.delete(0, "end")
        del fixtures[:]
        if not q:
            return
        cands = match_teams(q, game.team_names if game else {})
        if not cands:
            log("no team name match for %r (attach first, or use IDs)" % q)
            return
        for tid, n, _s in cands[:60]:
            flst.insert("end", "%s  (id %d)" % (n, tid))
            fixtures.append((0, tid, WILDCARD))  # pick fills home, away ANY
        log("team search: %d match(es). Load fixtures first to filter matches."
            % len(cands))

    def parse_id(s):  # kept for compatibility; use parse_team_field
        s = s.strip().upper()
        if s in ("ANY", "*", ""):
            return WILDCARD
        return int(s, 0) & 0xFFFFFFFF

    def on_add():
        if not game or not game.hooked:
            messagebox.showwarning("FIFA 21 Match Fixer",
                                   "Attach and enable the hooks first.")
            return
        try:
            home = parse_team_field(e_home.get(),
                                    game.team_names if game else {}, fcount)
            away = parse_team_field(e_away.get(),
                                    game.team_names if game else {}, fcount)
            hg = int(e_hg.get().strip())
            ag = int(e_ag.get().strip())
            if not (0 <= hg <= 99 and 0 <= ag <= 99):
                raise ValueError("goals must be 0-99")
            if hg > 9 or ag > 9:
                log("NOTE: %d:%d is an unusual score; the game may reject "
                    "it. If it does not apply, try a normal one like 0:3."
                    % (hg, ag))
            if len(pending) >= MAX_FIXES:
                raise GameError("list is full (%d matches)" % MAX_FIXES)
            pending.append((home, away, hg, ag))
            push_to_cave()
            log("queued: %s vs %s -> %d:%d (applies once)%s"
                % (diag_label(home), diag_label(away), hg, ag,
                   "; waiting for a free slot in the game queue"
                   if len(pending) > MAX_ENTRIES else ""))
            refresh_queue()
            queue_file_save(pending, game.team_names, log)
        except Exception as e:
            err("Add failed", e)

    def on_delete(queue_list=None):
        queue_list = queue_list or lst
        sel = queue_list.curselection()
        if not sel:
            messagebox.showinfo("FIFA 21 Match Fixer",
                                "Select a queued match first.")
            return
        try:
            i = sel[0]
            if i < len(pending):
                h, a, hg, ag = pending.pop(i)
                push_to_cave()
                log("deleted queued: %s vs %s -> %d:%d"
                    % (team_label(h), team_label(a), hg, ag))
            refresh_queue()
            queue_file_save(pending, game.team_names, log)
        except Exception as e:
            err("Delete failed", e)

    def on_clear():
        try:
            del pending[:]
            game.clear_entries()
            refresh_queue()
            queue_file_save([], game.team_names, log)
            log("list cleared")
        except Exception as e:
            err("Clear failed", e)

    def open_queue_window():
        """Open a separate, live view of the queued fixes."""
        existing = queue_window.get("window")
        if existing is not None and existing.winfo_exists():
            existing.deiconify()
            existing.lift()
            existing.focus_force()
            return
        win = tk.Toplevel(root)
        queue_window["window"] = win
        win.title("FIFA 21 Match Fixer - Queued Fixed Matches")
        win.geometry("760x420")
        win.configure(bg=BG)
        ttk.Label(win, text="QUEUED FIXED MATCHES (up to 100)",
                  style="Title.TLabel").pack(anchor="w", padx=12, pady=(12, 6))
        pop_list = dark_listbox(win, 14)
        queue_window["list"] = pop_list
        pop_list.pack(fill="both", expand=True, padx=12, pady=6)
        queue_views.append(pop_list)
        refresh_queue()
        buttons = ttk.Frame(win)
        buttons.pack(fill="x", padx=12, pady=(2, 12))
        ttk.Button(buttons, text="Refresh", command=refresh_queue).pack(side="left")
        ttk.Button(buttons, text="Delete selected",
                   command=lambda: on_delete(pop_list)).pack(side="left", padx=6)
        ttk.Button(buttons, text="Clear all", command=on_clear).pack(side="left", padx=6)
        win.protocol("WM_DELETE_WINDOW", lambda: close_queue_window(win))


    def close_queue_window(win):
        pop_list = queue_window.get("list")
        if pop_list in queue_views:
            queue_views.remove(pop_list)
        queue_window["window"] = None
        queue_window["list"] = None
        win.destroy()

    def on_close():
        _CANCEL.set()  # stop a running load worker at its next
                       # checkpoint instead of leaving it mid-scan
        if game:
            game.close(log)
        root.destroy()

    # ---------------- dark theme ----------------
    BG = "#12121a"
    PANEL = "#1b1b26"
    FIELD = "#10101a"
    BORDER = "#2c2c3a"
    FG = "#e8e8f2"
    DIM = "#8f8fa3"
    ACCENT = "#ff4655"
    ACCENT_HOVER = "#ff5f6d"
    ACCENT_DOWN = "#d33a47"

    root.configure(bg=BG)
    root.minsize(760, 820)

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass
    style.configure(".", background=BG, foreground=FG, fieldbackground=FIELD,
                    bordercolor=BORDER, darkcolor=BG, lightcolor=BORDER,
                    troughcolor=PANEL, font=("Segoe UI", 10))
    style.configure("TFrame", background=BG)
    style.configure("TLabel", background=BG, foreground=FG)
    style.configure("Dim.TLabel", background=BG, foreground=DIM)
    style.configure("Title.TLabel", background=BG, foreground=FG,
                    font=("Segoe UI", 14, "bold"))
    style.configure("By.TLabel", background=BG, foreground=ACCENT,
                    font=("Segoe UI", 9, "bold"))
    style.configure("Status.TLabel", background=BG, foreground=ACCENT,
                    font=("Segoe UI", 10, "bold"))
    style.configure("TLabelframe", background=BG, bordercolor=BORDER)
    style.configure("TLabelframe.Label", background=BG, foreground=DIM,
                    font=("Segoe UI", 9, "bold"))
    style.configure("TButton", background=PANEL, foreground=FG,
                    bordercolor=BORDER, padding=(12, 7), focuscolor=ACCENT)
    style.map("TButton",
              background=[("pressed", ACCENT_DOWN), ("active", "#2a2a3a")])
    style.configure("Accent.TButton", background=ACCENT, foreground="#ffffff",
                    bordercolor=ACCENT, padding=(16, 7),
                    font=("Segoe UI", 10, "bold"))
    style.map("Accent.TButton",
              background=[("pressed", ACCENT_DOWN),
                          ("active", ACCENT_HOVER)],
              bordercolor=[("pressed", ACCENT_DOWN),
                           ("active", ACCENT_HOVER)])
    style.configure("TCheckbutton", background=BG, foreground=FG)
    style.map("TCheckbutton", background=[("active", BG)],
              foreground=[("active", FG)])
    style.configure("TCombobox", fieldbackground=FIELD, background=PANEL,
                    foreground=FG, arrowcolor=FG, bordercolor=BORDER,
                    padding=4)
    style.map("TCombobox",
              fieldbackground=[("readonly", FIELD)],
              foreground=[("readonly", FG)],
              selectbackground=[("readonly", FIELD)],
              selectforeground=[("readonly", FG)])
    root.option_add("*TCombobox*Listbox*Background", FIELD)
    root.option_add("*TCombobox*Listbox*Foreground", FG)
    root.option_add("*TCombobox*Listbox*selectBackground", ACCENT)
    root.option_add("*TCombobox*Listbox*selectForeground", "#ffffff")

    style.configure("Dark.Vertical.TScrollbar", background=PANEL,
                    troughcolor=FIELD, bordercolor=BORDER, arrowcolor=FG,
                    darkcolor=PANEL, lightcolor=PANEL, relief="flat")
    style.map("Dark.Vertical.TScrollbar",
              background=[("pressed", ACCENT_DOWN), ("active", ACCENT)])

    def dark_entry(parent, width):
        return tk.Entry(parent, width=width, bg=FIELD, fg=FG,
                        insertbackground=FG, relief="flat",
                        highlightthickness=1, highlightbackground=BORDER,
                        highlightcolor=ACCENT, font=("Consolas", 10))

    def dark_listbox(parent, height):
        return tk.Listbox(parent, height=height, exportselection=False,
                          bg=FIELD, fg=FG, selectbackground=ACCENT,
                          selectforeground="#ffffff", relief="flat",
                          highlightthickness=1, highlightbackground=BORDER,
                          highlightcolor=ACCENT, activestyle="none",
                          font=("Consolas", 10))

    # ---------------- custom title bar (borderless window) ----------------
    root.overrideredirect(True)
    wstate = {"max": False, "geo": None, "dx": 0, "dy": 0}

    def _taskbar_fix():
        # a borderless window has no taskbar button by default; ask
        # Windows to show it like a normal window
        if sys.platform != "win32":
            return
        try:
            import ctypes
            root.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
            GWL_EXSTYLE = -20
            st = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            st = (st & ~0x00000080) | 0x00040000  # no TOOLWINDOW, APPWINDOW
            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, st)
            root.withdraw()
            root.after(10, root.deiconify)
        except Exception:
            pass

    def tb_minimize():
        try:
            root.overrideredirect(False)
            root.iconify()

            def _restore(_e=None):
                if root.state() == "normal":
                    root.unbind("<Map>", rid[0])
                    root.overrideredirect(True)
                    root.after(20, _taskbar_fix)
            rid = [root.bind("<Map>", _restore, add="+")]
        except Exception:
            pass

    def tb_maximize():
        if wstate["max"]:
            root.geometry(wstate["geo"])
            wstate["max"] = False
            btn_max.configure(text="\u25a1")
        else:
            wstate["geo"] = root.geometry()
            sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
            root.geometry("%dx%d+0+0" % (sw, sh - 40))
            wstate["max"] = True
            btn_max.configure(text="\u2750")

    def tb_press(e):
        wstate["dx"] = e.x_root - root.winfo_x()
        wstate["dy"] = e.y_root - root.winfo_y()

    def tb_drag(e):
        if wstate["max"]:
            return
        root.geometry("+%d+%d" % (e.x_root - wstate["dx"],
                                  e.y_root - wstate["dy"]))

    titlebar = tk.Frame(root, bg=PANEL, height=32)
    titlebar.pack(fill="x", side="top")
    titlebar.pack_propagate(False)
    tb_title = tk.Label(titlebar, text="  FIFA 21 Match Fixer  v1.0",
                        bg=PANEL, fg=FG, font=("Segoe UI", 9, "bold"))
    tb_title.pack(side="left")

    def _tb_btn(text, cmd, hover):
        b = tk.Label(titlebar, text=text, bg=PANEL, fg=FG, width=5,
                     font=("Segoe UI", 11))
        b.pack(side="right", fill="y")
        b.bind("<Button-1>", lambda e: cmd())
        b.bind("<Enter>", lambda e: b.configure(bg=hover))
        b.bind("<Leave>", lambda e: b.configure(bg=PANEL))
        return b

    _tb_btn("\u2715", on_close, ACCENT_DOWN)
    btn_max = _tb_btn("\u25a1", tb_maximize, "#2a2a3a")
    _tb_btn("\u2014", tb_minimize, "#2a2a3a")
    for w in (titlebar, tb_title):
        w.bind("<ButtonPress-1>", tb_press)
        w.bind("<B1-Motion>", tb_drag)
        w.bind("<Double-Button-1>", lambda e: tb_maximize())

    # thin frame line + bottom-right resize grip
    root.configure(highlightthickness=1, highlightbackground=BORDER,
                   highlightcolor=BORDER)
    grip = tk.Label(root, text="\u25e2", bg=BG, fg=DIM, cursor="size_nw_se",
                    font=("Segoe UI", 9))
    grip.place(relx=1.0, rely=1.0, anchor="se")
    gstate = {"w": 0, "h": 0, "x": 0, "y": 0}

    def grip_press(e):
        gstate.update(w=root.winfo_width(), h=root.winfo_height(),
                      x=e.x_root, y=e.y_root)

    def grip_drag(e):
        if wstate["max"]:
            return
        nw = max(760, gstate["w"] + e.x_root - gstate["x"])
        nh = max(820, gstate["h"] + e.y_root - gstate["y"])
        root.geometry("%dx%d" % (nw, nh))

    grip.bind("<ButtonPress-1>", grip_press)
    grip.bind("<B1-Motion>", grip_drag)
    root.after(50, _taskbar_fix)

    # ---------------- header + actions ----------------
    header = ttk.Frame(root)
    header.pack(fill="x", padx=14, pady=(14, 2))
    hleft = ttk.Frame(header)
    hleft.pack(side="left")
    ttk.Label(hleft, text="FIFA 21 MATCH FIXER",
              style="Title.TLabel").pack(anchor="w")
    ttk.Label(hleft, text="BY:MOHAMADMOSSA",
              style="By.TLabel").pack(anchor="w")
    ttk.Label(hleft, text="Version 1.0", style="Dim.TLabel").pack(
        anchor="w")
    ttk.Label(header, textvariable=status,
              style="Status.TLabel").pack(side="right")

    bar1 = ttk.Frame(root)
    bar1.pack(fill="x", padx=14, pady=(6, 10))
    ttk.Button(bar1, text="1. Attach && Hook", style="Accent.TButton",
               command=on_attach).pack(side="left")
    ttk.Button(bar1, text="Disable hooks",
               command=on_disable).pack(side="left", padx=8)
    # the Calendar hook checkbox is gone - the hook is always
    # on. cal_var stays set to 1 so on_attach() works unchanged.
    cal_var = tk.IntVar(value=1)

    # ---------------- fixtures ----------------
    ffrm = ttk.LabelFrame(
        root, text=" 2 · PICK THE MATCH  (no need to open the Calendar; the window stays responsive while it loads) ")
    ffrm.pack(fill="both", expand=True, padx=14, pady=(0, 10))
    fbar = ttk.Frame(ffrm)
    fbar.pack(fill="x", padx=8, pady=(8, 2))
    btn_load = ttk.Button(fbar, text="Load fixtures",
                          command=on_load_fixtures)
    btn_load.pack(side="left")
    btn_cancel = ttk.Button(fbar, text="Cancel", command=on_cancel_load)
    btn_cancel.pack(side="left", padx=6)
    btn_cancel.state(["disabled"])
    ttk.Label(fbar, text="Today:").pack(side="left", padx=(14, 4))
    e_today = dark_entry(fbar, 11)
    e_today.pack(side="left")
    e_today.bind("<Return>", on_set_today)
    ttk.Button(fbar, text="Set", command=on_set_today).pack(side="left", padx=4)
    show_past = tk.BooleanVar(value=False)
    ttk.Checkbutton(fbar, text="show past", variable=show_past,
                    command=apply_filters).pack(side="left", padx=10)
    style.configure("Load.Horizontal.TProgressbar", background=ACCENT,
                    troughcolor=PANEL, bordercolor=BORDER,
                    lightcolor=ACCENT, darkcolor=ACCENT)
    fprog = ttk.Frame(ffrm)
    fprog.pack(fill="x", padx=8, pady=(4, 0))
    pbar = ttk.Progressbar(fprog, orient="horizontal", mode="determinate",
                           maximum=100, length=260,
                           style="Load.Horizontal.TProgressbar")
    pbar.pack(side="left")
    plabel = ttk.Label(fprog, text="0%  idle", style="Dim.TLabel")
    plabel.pack(side="left", padx=8)
    fbar2 = ttk.Frame(ffrm)
    fbar2.pack(fill="x", padx=8, pady=(4, 2))
    ttk.Label(fbar2, text="competition:").pack(side="left", padx=(0, 4))
    c_comp = ttk.Combobox(fbar2, width=18, state="readonly", values=[ALL_TXT])
    c_comp.set(ALL_TXT)
    c_comp.pack(side="left")
    c_comp.bind("<<ComboboxSelected>>", apply_filters)
    ttk.Label(fbar2, text="league:").pack(side="left", padx=(10, 4))
    c_league = ttk.Combobox(fbar2, width=14, state="readonly", values=[ALL_TXT])
    c_league.set(ALL_TXT)
    c_league.pack(side="left")
    c_league.bind("<<ComboboxSelected>>", on_league_pick)
    ttk.Label(fbar2, text="club:").pack(side="left", padx=(10, 4))
    c_club = ttk.Combobox(fbar2, width=18, values=[])
    c_club.pack(side="left")
    c_club.bind("<KeyRelease>", update_club_values)
    c_club.bind("<<ComboboxSelected>>", apply_filters)
    c_club.bind("<Return>", on_find_team)
    ttk.Label(fbar2, text="show:", style="Dim.TLabel").pack(side="left",
                                                            padx=(8, 4))
    c_scope = ttk.Combobox(fbar2, width=19, state="readonly",
                           values=[SCOPE_CLUB, SCOPE_COMPS])
    c_scope.set(SCOPE_COMPS)
    c_scope.pack(side="left")
    c_scope.bind("<<ComboboxSelected>>", apply_filters)
    ttk.Button(fbar2, text="Find", command=on_find_team).pack(side="left",
                                                             padx=6)
    fl_wrap = ttk.Frame(ffrm)
    fl_wrap.pack(fill="both", expand=True, padx=8, pady=(4, 8))
    flst = dark_listbox(fl_wrap, 11)
    fl_sb = ttk.Scrollbar(fl_wrap, orient="vertical", command=flst.yview,
                          style="Dark.Vertical.TScrollbar")
    flst.configure(yscrollcommand=fl_sb.set)
    fl_sb.pack(side="right", fill="y")
    flst.pack(side="left", fill="both", expand=True)
    flst.bind("<Double-Button-1>", on_fixture_pick)
    flst.bind("<<ListboxSelect>>", on_fixture_pick)

    # ---------------- score ----------------
    frm = ttk.LabelFrame(
        root, text=" 3 · SCORE  (team names or IDs; ANY = any team) ")
    frm.pack(fill="x", padx=14, pady=(0, 10))
    inner = ttk.Frame(frm)
    inner.pack(anchor="w", padx=8, pady=6)
    ttk.Label(inner, text="Home team", style="Dim.TLabel").grid(
        row=0, column=0, sticky="w", padx=4)
    ttk.Label(inner, text="Away team", style="Dim.TLabel").grid(
        row=0, column=1, sticky="w", padx=4)
    ttk.Label(inner, text="Home goals", style="Dim.TLabel").grid(
        row=0, column=2, sticky="w", padx=4)
    ttk.Label(inner, text="Away goals", style="Dim.TLabel").grid(
        row=0, column=3, sticky="w", padx=4)
    e_home = dark_entry(inner, 17)
    e_away = dark_entry(inner, 17)
    e_hg = dark_entry(inner, 6)
    e_ag = dark_entry(inner, 6)
    e_home.grid(row=1, column=0, padx=4, pady=(4, 6), ipady=3)
    e_away.grid(row=1, column=1, padx=4, pady=(4, 6), ipady=3)
    e_hg.grid(row=1, column=2, padx=4, pady=(4, 6), ipady=3)
    e_ag.grid(row=1, column=3, padx=4, pady=(4, 6), ipady=3)
    ttk.Button(inner, text="Add match", style="Accent.TButton",
               command=on_add).grid(row=1, column=4, padx=12)

    # ---------------- queue ----------------
    mid = ttk.LabelFrame(
        root, text=" QUEUED FIXED MATCHES  (up to 100; each applies once; auto-saved, restored on Attach) ")
    mid.pack(fill="both", expand=True, padx=14, pady=(0, 10))
    lst = dark_listbox(mid, 5)
    lst.pack(fill="both", expand=True, padx=8, pady=(8, 4))
    btns = ttk.Frame(mid)
    btns.pack(fill="x", padx=8, pady=(0, 8))
    ttk.Button(btns, text="Refresh", command=refresh_queue).pack(side="left")
    ttk.Button(btns, text="Delete selected",
               command=on_delete).pack(side="left", padx=6)
    ttk.Button(btns, text="Clear all",
               command=on_clear).pack(side="left", padx=6)
    ttk.Button(btns, text="Open separate window",
               command=open_queue_window).pack(side="right")
    pause_var = tk.IntVar(value=0)
    queue_views = [lst]
    queue_window = {"window": None, "list": None}

    # ---------------- log (foldable) ----------------
    lfrm = ttk.LabelFrame(root, text=" LOG ")
    lfrm.pack(fill="x", padx=14, pady=(0, 12))
    lbar = ttk.Frame(lfrm)
    lbar.pack(fill="x", padx=8, pady=(8, 2))
    log_body = ttk.Frame(lfrm)
    txt = scrolledtext.ScrolledText(log_body, height=10, state="disabled",
                                    bg="#0c0c14", fg="#c7c9d4",
                                    insertbackground=FG, relief="flat",
                                    highlightthickness=1,
                                    highlightbackground=BORDER,
                                    font=("Consolas", 9))
    txt.pack(fill="both", expand=True, padx=8, pady=(2, 8))
    log_state = {"visible": False}

    def toggle_log():
        if log_state["visible"]:
            log_body.pack_forget()
            btn_log.configure(text="Show log")
            log_state["visible"] = False
        else:
            log_body.pack(fill="both", expand=True)
            btn_log.configure(text="Hide log")
            log_state["visible"] = True

    btn_log = ttk.Button(lbar, text="Show log", command=toggle_log)
    btn_log.pack(side="left")
    ttk.Button(lbar, text="Copy log", command=copy_log).pack(side="left",
                                                             padx=6)
    # log starts hidden; the Show log button packs log_body

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.after(60, _drain_ui)
    root.after(1000, poll_queue)
    root.after(1500, fast_poll)
    if sys.platform != "win32":
        status.set("This tool only runs on Windows")
    root.mainloop()


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    run_ui()
