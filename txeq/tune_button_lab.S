// EW1.38 emulator only. State is in the checked gap before the EQ panel.
.syntax unified
.arm
.text
.equ state, TUNE_STATE
.equ scan, 0x203e1f1d
.equ status, 0x203806f4
.equ vfo, 0x203e84bf
.equ hold_ticks, 200

// Only defer the physical AUTO TUNE action after native assignment and filtering.
dispatch:
    ldr ip, =0x2038042c
    ldrb r1, [ip, #4]
    cmp r1, #12
    ldrbeq r1, [ip, #5]
    cmpeq r1, #11
    ldrheq r1, [ip, #18]
    cmpeq r1, #0x4e
    cmpeq r0, #0x4e
    bne original
    ldr r1, =scan
    ldrb r1, [r1]
    cmp r1, #0x10
    bne original
    ldr r1, =status
    ldrb r1, [r1]
    tst r1, #0x80
    bne original
    ldr r1, =vfo
    ldrb r1, [r1, #1]
    tst r1, #0x0a
    bne original
    ldr r1, =0x203ebc33
    ldrb r1, [r1]
    cmp r1, #0x80
    bhs original
    ldr r1, =0x20401f6a
    ldrb r1, [r1]
    tst r1, #1
    bne original
    ldr r1, =0x203809b0
    ldr r1, [r1]
    cmp r1, #0
    bne original
    adr r0, tap
    adr r1, hold
    mov r2, #hold_ticks
    mov r3, #0
    push {r4, lr}
    ldr ip, =0x2007d514
    blx ip
    mov r0, #0
    pop {r4, pc}
original:
    ldr pc, =0x2007d2f0
tap:
    ldr pc, =0x20082d4c
hold:
    ldr r1, =state
    mov r0, #1
    strb r0, [r1]
    mov r0, #0
    bx lr

// The native callback is one-shot. Check release on every subsequent scan.
poll:
    ldr r1, =state
    ldrb r0, [r1]
    cmp r0, #0
    beq check_callbacks
    ldr r2, =scan
    ldrb r2, [r2]
    and r2, r2, #0x10
    cmp r2, #0x10
    ldreq r2, =vfo
    ldrbeq r2, [r2, #1]
    tsteq r2, #0x0a
    movne r0, #0
    strbne r0, [r1]
check_callbacks:
    ldr pc, =0x2007d484

// Assert the normal TX request only while the button owns the tune operation.
send:
    ldr r1, =state
    ldrb r1, [r1]
    cmp r1, #0
    movne r0, #1
    bxne lr
    ldr pc, =0x2010f73c

// Keep the saved mode untouched. Substitute CW for the transmitting VFO.
mode:
    mov r0, sl
    ldr r1, =state
    ldrb r1, [r1]
    cmp r1, #1
    cmpeq r5, #0
    cmpeq r6, #0
    bne mode_done
    ldr r1, =status
    ldrb r1, [r1]
    tst r1, #0x80
    beq mode_done
    mov r0, #2
mode_done:
    ldr pc, =0x200d44f4

// Mode 2/3 uses the CW key input and control word bit 16.
key:
    ldr r0, =state
    ldrb r0, [r0]
    cmp r0, #0
    orrne r1, r1, #0x20
    tst r1, #0x20
    ldr pc, =0x2011b8a8
.ltorg
