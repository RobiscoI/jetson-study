<!-- 제출하지 않은 초안입니다. 제출은 사용자가 직접 합니다(요구사항 FR-06). 연락처와 라이선스 정보는 넣지 않았습니다.
     아래 "Actual result"의 횟수는 2026-12-31에 잰 값입니다(3.5, output/run-136). -->

# MATLAB ends with an access violation when main code reads a struct property that a timer callback writes

## Summary

While a function reads a struct-valued property of a handle object in a loop, a `timer` callback replaces the same
property. MATLAB then ends with an access violation (0xC0000005). Less often the process survives and the read fails with
`MATLAB:nonExistentField` for a field that every assigned struct contains.

Nothing else is needed: no toolbox, no MEX or .NET code, no figure.

## Environment

| Item | Value |
| --- | --- |
| MATLAB | R2026b Update 1 (26.2.0.3433840), 64-bit |
| Operating system | Windows 11 Pro 10.0.26300 |
| How it was started | `matlab -batch`, and the desktop with `matlab -wait -r` (a new process for each run) |

We also saw the same symptoms in our own application on a second PC with R2026b Update 3. The reduced code below was not
run there.

## Steps to reproduce

Files: `SharedState.m` (a handle class with one struct-valued property) and `reproTimerRead.m`.

```
matlab -batch "reproTimerRead(8)"            % callback replaces the property that the loop reads
matlab -batch "reproTimerRead(8, false)"     % control: callback replaces the property of another object
```

The loop only reads (`numel(box.S.T) + box.S.Id`). The callback runs every 1 ms, copies the struct, appends to one field
and assigns the struct back.

## Expected result

Both commands print `no crash: ...`. A property read should return either the old or the new value.

## Actual result

| Command | Started with | Runs | Ended with an access violation | Finished normally |
| --- | --- | --- | --- | --- |
| `reproTimerRead(8)` | `-batch` | 10 | 10 | 0 |
| `reproTimerRead(8, false)` (control) | `-batch` | 10 | 0 | 10 (67.6 million reads in total) |
| `reproTimerRead(8)` | desktop | 6 | 5 | 0 (one run was still open after 90 s and we stopped it) |
| `reproTimerRead(8, false)` (control) | desktop | 6 | 0 | 6 |

Fault locations (exception code 0xC0000005):

| Module | Offset | Source | Where we saw it |
| --- | --- | --- | --- |
| `libmwlxeindexing.dll` | 0xebde0, 0xebf18 | Windows application log (event 1000) and MATLAB crash reports | loops whose callback reads, changes and writes back the struct, like the one above |
| `libut.dll` | 0x4dfdb | Windows application log | our application (all 8 crashes that Windows recorded in two series) |
| `libut.dll` | 0x4dfca | Windows application log | a loop like the one above (1 crash) |
| `libut.dll` | 0x4dfdb | MATLAB crash report | a loop whose callback only assigns a new struct (1 crash) |
| `libmx.dll` | 0x38d14 | MATLAB crash report | a loop that also caught and inspected read errors (1 crash) |
| unknown (no module name) | differs per run | Windows application log | a loop whose callback replaces a whole handle object (5 of 5 crashes, matched by time) |

We have four crash reports from reduced loops. In three of them the top of the stack looks up a field of a scalar struct
(`rdot_reference_scalar_struct`, or `ut_ghash_query_element` called from `rdot_scalar_struct`). In the fourth it is
`mxGetClassName`.

Windows did not record an event for every crash. We counted a run as crashed when MATLAB printed the access violation
report. The desktop runs left no output, so there we used the Windows application log: all five have an event 1000 with
exception code 0xC0000005 in `libmwlxeindexing.dll` at 0xebde0.

## What we tried

- The callback assigns a new struct without reading the old one: 1 of 10 runs of 8 s ended with the access violation and
  3 other runs reported `MATLAB:nonExistentField`. With read, change and write back it was 12 of 18 runs and 0 of 18.
- The property holds a handle object with immutable values and the callback replaces the whole object: 5 of 6 runs ended
  with the access violation.
- The callback changes a different property of the same object: no failure in 10 runs of 8 s.
- The property holds a numeric array instead of a struct: no failure in 4 runs of 8 s.
- Avoiding it: the main code does not read the property. It hands a request object to the callback, the callback fills
  the object once and sets a logical flag, and the main code waits with `pause` until the flag is set: no failure in
  30 runs of 8 s (42,448 requests).

## Questions

1. Is it supported to read a handle object's property in main code while a timer callback assigns the same property?
2. Is this a known defect, and is there a fixed release or update?
