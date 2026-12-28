SECTIONS {
 . = 0x20379e00;
 .text : { *(.text*) }
 .rodata : { *(.rodata*) }
 .ARM.exidx : { *(.ARM.exidx*) }
 .data : { *(.data*) }
 .bss : { *(.bss*) *(COMMON) }
 ASSERT(. <= 0x2037f000, "ARM panel exceeds virtual allocation")
}
