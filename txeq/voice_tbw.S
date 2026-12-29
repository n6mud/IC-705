.syntax unified
.arm
.text
// Called immediately after the RX mode conversion in the 0x22 builder.
// r0-r2 are scratch. Preserve the native data-mode and non-SSB path.
    strb r0, [sp, #0x25]
    ldrb r0, [sp, #0x26]
    cmp r0, #1
    bhi cached

    // Mirror the TX VFO and DATA selection at application offset 0xceea8.
    ldr r1, =0x203e84bf
    ldrb r0, [r1, #1]
    ubfx r0, r0, #1, #1
    rsb r0, r0, r0, lsl #3
    ldr r1, =0x203e2120
    add r1, r1, r0
    ldrb r0, [r1, #0xf]
    cmp r0, #0x20
    bhs cached
    ldrb r0, [r1, #0x10]
    tst r0, #1
    bne cached

    // Read the current preset for the selected voice source, even when
    // the settings copy in r6 still holds the previous preset.
    ldr r2, =0x203eaa49
    ldrb r0, [r2, #0x6d9]
    add r0, r2, r0
    ldrb r0, [r0, #0x6f0]
    cmp r0, #2
    bhi cached
    add r2, r2, r0, lsl #1
    ldrb r0, [r2, #0x2a]
    ldrb r2, [r2, #0x2b]
    cmp r0, #15
    bhi cached
    cmp r2, #7
    bhi cached
    ldr r1, [sp, #0x24]
    bfi r1, r0, #0, #4
    mov r0, r2
    // Resume the existing high-edge and flag packing code.
    .word 0xeeee0001
cached:
    .word 0xeeee0002
    .ltorg
