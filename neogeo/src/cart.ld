OUTPUT_ARCH(m68k)
ENTRY(user)
MEMORY { rom (rx) : ORIGIN = 0, LENGTH = 1M   ram (rw) : ORIGIN = 0x100000, LENGTH = 0xE400 }
SAVE_SIZE = 256;
SECTIONS
{
  .header : { KEEP(*(.header)) } > rom
  .text : { *(.text .text.*) *(.rodata .rodata.*) . = ALIGN(4); } > rom
  _data_rom = LOADADDR(.data);
  .data : { _data = .; *(.data .data.*) . = ALIGN(4); _edata = .; } > ram AT > rom
  .bss (NOLOAD) : { _bss = .; *(.bss .bss.*) *(COMMON) . = ALIGN(4); _ebss = .; } > ram
  .save (NOLOAD) : { *(.save) } > ram
  /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) }
}
