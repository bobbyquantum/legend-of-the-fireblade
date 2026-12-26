OUTPUT_ARCH(m68k)
ENTRY(_start)
SECTIONS
{
  .text 0xC00000 : { *start*.o(.text) *(.text .text.*) *(.rodata .rodata.*) }
  .data : { *(.data .data.* .bss .bss.* COMMON) }
  ASSERT(SIZEOF(.data) == 0, "the system ROM's variables live in Vars")
  /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) }
}
