"""Trace the decoded W1.3 shared-enable branches to the native sample loop."""
import json
import re
from w13_lab import lab, check, test_loader, SW, HOOK, ENABLE
cfg = json.loads((lab/'results.json').read_text())
test_loader((lab/'verified/dsp.image.bin').read_bytes(), cfg)
code = {}
for line in (lab/'sharc.txt').read_text().splitlines():
    address, instruction = line.split('  ', 1)
    code[int(address,16)] = instruction
rows = []
for enabled in (0,1):
 for selector in range(6):
  for low in range(4):
      command = (selector & 3) | ((selector & 4) << 4) | (low << 2)
      pc, zero, cleared, trace = HOOK, False, [], []
      for step in range(40):
          trace.append(hex(pc))
          instruction = code[pc]
          if pc == SW+18:
              outcome = 'cascade'
              break
          if pc == SW+25:
              outcome = 'bypass'
              break
          if instruction.startswith('JUMP'):
              target = int(re.search(r'0x([0-9a-f]+)',instruction)[1],16)
              pc = target if 'IF SZ' not in instruction or zero else pc+3
          elif 'FEXT' in instruction:
              bit = int(re.search(r'BY 0x([0-9a-f]+)',instruction)[1],16)
              zero = not bool(enabled & (1 << bit))
              pc += 3
          elif instruction.startswith('MOVE DM('):
              cleared.append(int(re.search(r'0x([0-9a-f]+)',instruction)[1],16))
              pc += 3
          elif pc in (SW, SW+15):
              pc += 3
          else:
              raise AssertionError(instruction)
      else:
          raise AssertionError('trace did not terminate')
      check((outcome == 'cascade') == bool(enabled), 'selector route')
      if outcome == 'bypass':
          check(cleared == list(range(0xc2438,0xc2442)), 'delay reset addresses')
      rows.append(dict(enabled=enabled, selector=selector, low=low, command=command, outcome=outcome, trace=trace))
check(code[SW+50] == 'MOVE I3 = 0xb8ca2', 'input buffer')
check(code[SW+53] == 'MOVE I5 = 0xb8ca2', 'output buffer')
check(code[0x12e048] == 'MOVE R4 = PASS R14, R8 = DM(I3, M6)', 'sample load')
check(code[0x12e052] == 'MOVE R15 = R15 - 1, DM(I5, M6) = R0', 'sample store')
(lab/'route-trace.json').write_text(json.dumps(rows,indent=2))
check(code[SW] == f'MOVE R2 = DM({hex(ENABLE)})', 'independent enable source')
print('48 routes passed: shared enable/bypass across all six SSB bandwidths and four low cuts.')
print('Scope: decoded branch trace and native loop inspection, not full SHARC execution.')

