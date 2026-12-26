/* One hunk: code, read-only data, data and bss together, loaded into Chip
 * RAM (tools/disk/elf2hunk.py --chip) so sprites, bobs and the copper list need
 * no copying. */
ENTRY(_start)
SECTIONS
{
    . = 0;
    .text : {
        *(.text.start)
        *(.text .text.*)
        *(.rodata .rodata.*)
        *(.data .data.*)
        . = ALIGN(4);
        __bss_start = .;            /* not on the disk: start.S clears it (elf2hunk.py) */
        *(.bss .bss.*)
        *(COMMON)
        . = ALIGN(8);
        _end = .;
    }
    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.gnu.attributes) }
}
