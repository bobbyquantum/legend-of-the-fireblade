; Legend of the Fireblade: the Neo Geo version's sound program (Z80, 4 MHz, YM2610). Assembled by neogeo/tools/build_sound.py
; with sdasz80, which also writes the tables at the end (tables.inc).
;
; The music is streamed: each tune is a recording, its middle (left + right) on the ADPCM-B channel and its sides
; (left - right) on ADPCM-A channel 5 (left) and, upside down, channel 6 (right), so that L = M + S and R = M - S.
; ADPCM-B's end tells when a recording's part is over; both start again together, so they can't drift apart. A side's
; recording that crosses a megabyte, which a sample may not, is in pieces: the end of one starts the next.
; Sound effects have ADPCM-A channels 1 to 4.
;
; Nothing here waits for an interrupt: the main loop polls the chip's end flags, and every register written polls
; them too, so that a tune's next part starts within a few microseconds whatever else is going on.

        .module driver
        .area   CODE (ABS)

RING    = 0xf900                ; the commands received, 32
RAM     = 0xf800
wr      = RAM                   ; where the next goes (word; NMI's)
rd      = RAM+2                 ; the next to look at
step    = RAM+4                 ; the tune's next part
music   = RAM+6                 ; a tune is on
paused  = RAM+7
fade    = RAM+8                 ; steps faded, 0 not
fading  = RAM+9
used    = RAM+10                ; effect channels that have been started, a bit each
clock   = RAM+11                ; effects started so far
ticks   = RAM+32
marked  = RAM+33                ; the marker is on
chans   = RAM+16                ; per effect channel: effect, its priority, clock when it started, -
spin    = RAM+64                ; where the program waits while the cartridge is changed
STACK   = 0xfff0

SIDES   = 0x30                  ; ADPCM-A channels 5 and 6
B_END   = 0x80                  ; status bits
A_END   = 0x10
MARK    = 0x08
TICK    = 256-95
STEP_LATE = 12                  ; clocks / 4 from that moment to the start: in the middle of a chip's sample

        .org    0x0000
        di
        im      1
        ld      sp,#STACK
        jp      init

        .org    0x0038
        ei
        reti

        .org    0x0066          ; NMI: a command from the 68000
        push    af
        in      a,(0x00)
        or      a
        jr      z,3$
        cp      #1
        jp      z,change
        cp      #3
        jp      z,restart
        push    hl
        ld      hl,(wr)
        ld      (hl),a
        inc     l
        res     5,l
        ld      (wr),hl
        pop     hl
        or      #0x80
        out     (0x0c),a
3$:     pop     af
        retn

restart:                        ; command 3
        out     (0x18),a        ; no more NMIs for now
        ld      sp,#STACK
        ld      hl,#0
        push    hl
        retn

change:                         ; command 1: the cartridge is about to be changed: wait in RAM
        out     (0x18),a
        ld      sp,#STACK
        xor     a
        out     (0x0c),a
        call    silence
        ld      hl,#0xfe18      ; jr to itself
        ld      (spin),hl
        ld      hl,#spin
        push    hl
        ld      a,#1
        out     (0x0c),a
        out     (0x08),a
        retn

; ---- the chip ---- D: register, E: value. wa: FM, SSG, ADPCM-B, flags; wb: ADPCM-A
wa:     call    rawa
        jr      poll
wb:     call    rawb
poll:   in      a,(0x06)
        and     #B_END+A_END
        ret     z
        push    bc
        push    de
        push    hl
        call    event
        pop     hl
        pop     de
        pop     bc
        ret

rawa:   ld      a,d
        out     (0x04),a
        nop
        nop
        ld      a,e
        out     (0x05),a
        ex      (sp),hl         ; 83 clocks of the chip's
        ex      (sp),hl
        ret
rawb:   ld      a,d
        out     (0x06),a
        nop
        nop
        ld      a,e
        out     (0x07),a
        ex      (sp),hl
        ex      (sp),hl
        ret

silence:                        ; (from the NMI too: only raw writes)
        ld      de,#0x1001      ; ADPCM-B off
        call    rawa
        ld      de,#0x1000
        call    rawa
        ld      de,#0x00bf      ; ADPCM-A off
        call    rawb
        ld      de,#0x1cbf      ; no flags
        call    rawa
        ld      de,#0x1c00
        jr      rawa

; ---- the start ----
init:   out     (0x18),a
        ld      hl,#RAM
        ld      de,#RAM+1
        ld      bc,#0x011f+0x20
        ld      (hl),#0
        ldir
        ld      hl,#RING
        ld      (wr),hl
        ld      (rd),hl
        ld      hl,#setup
1$:     ld      d,(hl)
        inc     hl
        ld      a,d
        inc     a
        jr      z,2$
        ld      e,(hl)
        inc     hl
        call    rawa
        jr      1$
2$:     call    silence
        ld      de,#0x013f      ; ADPCM-A total level
        call    rawb
        in      a,(0x00)
        xor     a
        out     (0x0c),a
        out     (0x08),a        ; NMIs on
        call    mark
        ld      bc,#0x0004
        call    measure

main:   call    poll
        ld      hl,(rd)
        ld      a,(wr)
        cp      l
        jr      z,1$
        ld      a,(hl)
        inc     l
        res     5,l
        ld      (rd),hl
        call    command
        jr      main
1$:     in      a,(0x04)
        and     #2              ; timer B
        call    nz,tick
        jr      main

setup:  .db     0x07,0x3f, 0x08,0, 0x09,0, 0x0a,0               ; SSG off
        .db     0x28,0x01, 0x28,0x02, 0x28,0x05, 0x28,0x06      ; FM off
        .db     0x24,0xff, 0x25,0x01, 0x26,TICK, 0x27,0x3f    ; timers: A 54 us, B 27.4 ms
        .db     0xff

; ---- in step ----
; ADPCM-A starts its recordings on every third of the chip's samples, 54 us, ADPCM-B on any. For the sides to be as late
; after the middle every time, a part starts at the same moment of the three (in_step): timer A goes round with them. It is
; set off by the end of a recording that isn't heard, on the last effect channel, and again every 0.2 s if that is free:
; in an emulator the chip's timers and its samples may not have quite the same clock.
; (Its flag's reads are 20 clocks of the Z80's apart, the chip's samples 72.)
mark:   ld      hl,#marker      ; start that recording: 27.65 ms
1$:     ld      d,(hl)
        inc     hl
        ld      e,(hl)
        inc     hl
        call    rawb
        ld      a,d
        or      a
        jr      nz,1$
        ret
marker: .db     0x0b,0, 0x13,0, 0x1b,0, 0x23,0, 0x2b,0, 0x00,MARK

measure:                        ; wait for its end, B * 0.045 ms and C - 1 times 11.5 ms at the most
        ld      a,#0x27
        out     (0x04),a
        ld      de,#0x0f00+MARK+B_END
        call    2$
        and     #MARK           ; (as many clocks from the flag to the write, always)
        jr      z,1$
        ld      a,#0x0e         ; timer A off, and on
        out     (0x05),a
        ex      (sp),hl
        ex      (sp),hl
        ld      a,d
        out     (0x05),a
        ex      (sp),hl
        ex      (sp),hl
1$:     ld      de,#0x1c00+MARK
        call    rawa
        ld      de,#0x1c00
        jp      rawa
2$:     .rept   8
        in      a,(0x06)
        and     e
        ret     nz
        .endm
        djnz    2$
        dec     c
        jr      nz,2$
        ret

in_step:
        ld      de,#0x271f      ; its flag down
        call    rawa
        .rept   13
        in      a,(0x04)
        rrca
        ret     c
        .endm
        ret

tick:                           ; every 27.4 ms
        ld      de,#0x272f
        call    wa
        ld      hl,#ticks
        ld      a,(hl)
        inc     (hl)
        and     #7
        jr      z,1$
        dec     a
        jr      nz,3$
        ld      hl,#marked      ; it was started at the last tick: its end is near, if no effect has taken the channel
        ld      a,(hl)
        or      a
        jr      z,3$
        ld      (hl),#0
        ld      bc,#0x1201
        call    measure
        jr      3$
1$:     in      a,(0x06)        ; is the channel free?
        cpl
        ld      hl,#used
        and     (hl)
        ld      (hl),a
        and     #MARK
        jr      nz,3$
        ld      de,#0x1c00+MARK
        call    wa
        ld      de,#0x1c00
        call    wa
        call    mark
        ld      a,#1
        ld      (marked),a
3$:     ld      a,(fading)
        or      a
        ret     z
        ld      hl,#fade
        inc     (hl)
        ld      a,(hl)
        cp      #FADE_STEPS
        jp      c,volumes
        jp      stop

; ---- commands ----
command:
        cp      #0x60
        jr      c,1$
        sub     #0x60
        cp      #NUM_EXTRA
        ret     nc
        add     a,#NUM_SFX
        jp      effect
1$:     cp      #0x40
        jr      c,2$
        sub     #0x40
        cp      #NUM_SFX
        ret     nc
        jp      effect
2$:     cp      #0x10
        jr      c,3$
        sub     #0x10
        cp      #NUM_TUNES
        ret     nc
        jp      play
3$:     cp      #4
        jr      z,stop
        cp      #5
        jr      z,fade_out
        cp      #6
        jr      z,pause
        cp      #7
        jr      z,resume
        cp      #8
        ret     nz
        call    stop
        ld      de,#0x008f      ; the effects
        call    wb
        ld      de,#0x1c0f
        call    wa
        ld      de,#0x1c00
        call    wa
        xor     a
        ld      (used),a
        ret

fade_out:
        ld      a,(music)
        or      a
        ret     z
        ld      (fading),a
        ret

pause:  ld      a,#1
        jr      paus1
resume: xor     a
paus1:  ld      (paused),a
        ld      a,(music)
        or      a
        ret     z
        jr      volumes

stop:   xor     a
        ld      (music),a
        ld      (fade),a
        ld      (fading),a
        ld      (paused),a
        ld      de,#0x1001
        call    rawa
        ld      de,#0x1000
        call    rawa
        ld      de,#0x0080+SIDES
        call    rawb
        ld      de,#0x1c00+B_END+SIDES
        call    rawa
        ld      de,#0x1c00
        jp      rawa

; the tune's volumes, as faded or paused
volumes:
        ld      hl,#fade_table
        ld      a,(paused)
        or      a
        jr      z,1$
        ld      a,#FADE_STEPS
        jr      2$
1$:     ld      a,(fade)
2$:     add     a,a
        ld      e,a
        ld      d,#0
        add     hl,de
        ld      d,#0x1b
        ld      e,(hl)
        call    wa
        inc     hl
        ld      a,(hl)          ; (0 there: silent)
        or      a
        jr      z,3$
        or      #0x80           ; left
3$:     ld      e,a
        ld      d,#0x0c
        call    wb
        ld      a,(hl)
        or      a
        jr      z,4$
        or      #0x40           ; right
4$:     ld      e,a
        ld      d,#0x0d
        jp      wb

; ---- a tune ---- A: which. Its table: delta-N, then its parts (9 bytes, tables.inc)
play:   push    af
        call    stop
        pop     af
        add     a,a
        ld      e,a
        ld      d,#0
        ld      hl,#tunes
        add     hl,de
        ld      a,(hl)
        inc     hl
        ld      h,(hl)
        ld      l,a
        ld      d,#0x19         ; delta-N
        ld      e,(hl)
        call    rawa
        inc     hl
        ld      d,#0x1a
        ld      e,(hl)
        call    rawa
        inc     hl
        ld      de,#0x11c0      ; both sides
        call    rawa
        push    hl
        call    volumes
        pop     hl
        ld      (step),hl
        call    preload
        ld      a,#1
        ld      (music),a
        jr      next            ; the first part

; a flag is up
event:  in      a,(0x06)
        ld      c,a
        ld      a,(music)
        or      a
        jr      z,clear
        ld      hl,(step)
        ld      a,(hl)          ; 0: it follows ADPCM-B's end, 1: ADPCM-A's
        or      a
        jr      z,2$
        bit     7,c
        jr      z,next          ; as it should be
1$:     ld      de,#9           ; (B is over already: on to the part that follows it)
        add     hl,de
        ld      a,(hl)
        cp      #1
        jr      z,1$
        cp      #0xff
        call    z,loop
        ld      (step),hl
        call    preload
        jr      next
2$:     bit     7,c
        jr      nz,next
clear:  ld      de,#0x1c00+SIDES                ; the sides are over before the middle: nothing to do
        call    rawa
        ld      a,(music)
        or      a
        jr      nz,3$
        ld      de,#0x1c00+B_END
        call    rawa
3$:     ld      de,#0x1c00
        jp      rawa

; start the tune's next part, then get the one after it ready
next:   ld      hl,(step)
        ld      b,(hl)
        inc     hl
        inc     hl
        inc     hl
        ld      e,(hl)          ; the sides' end
        ld      d,#0x24
        call    rawb
        ld      d,#0x25
        call    rawb
        inc     hl
        ld      e,(hl)
        ld      d,#0x2c
        call    rawb
        set     7,e
        ld      d,#0x2d
        call    rawb
        inc     hl
        inc     hl
        inc     hl
        ld      a,b
        or      a
        jr      nz,1$
        ld      e,(hl)          ; the middle's
        ld      d,#0x14
        call    rawa
        inc     hl
        ld      e,(hl)
        ld      d,#0x15
        call    rawa
        inc     hl
        ld      de,#0x1c00+B_END+SIDES
        call    rawa
        call    in_step
        .rept   STEP_LATE
        nop
        .endm
        ld      de,#0x1080
        call    rawa
        jr      2$
1$:     inc     hl
        inc     hl
        ld      de,#0x1c00+SIDES
        call    rawa
2$:     ld      de,#0x0000+SIDES
        call    rawb
        ld      de,#0x1c00
        call    rawa
        ld      a,(hl)
        cp      #0xff
        call    z,loop
        ld      (step),hl

; the next part's starts, which the chip only looks at when it starts
preload:
        ld      hl,(step)
        ld      b,(hl)
        inc     hl
        ld      e,(hl)
        ld      d,#0x14
        call    rawb
        ld      d,#0x15
        call    rawb
        inc     hl
        ld      e,(hl)
        ld      d,#0x1c
        call    rawb
        set     7,e
        ld      d,#0x1d
        call    rawb
        ld      a,b
        or      a
        ret     nz
        inc     hl
        inc     hl
        inc     hl
        ld      e,(hl)
        ld      d,#0x12
        call    rawa
        inc     hl
        ld      e,(hl)
        ld      d,#0x13
        jp      rawa

loop:   inc     hl              ; HL: 0xff and the part it goes back to
        ld      a,(hl)
        inc     hl
        ld      h,(hl)
        ld      l,a
        ret

; ---- a sound effect ---- A: which. On the channel that plays it already, or a free one, or the least important one's
effect: ld      c,a
        call    entry
        ld      a,(ix)          ; its priority
        ld      (clock-1+4),a   ; (kept at `clock`+3)
        in      a,(0x06)
        cpl
        ld      hl,#used
        and     (hl)
        ld      (hl),a          ; those still playing
        ld      b,a
        ld      hl,#chans
        ld      e,#0            ; the same one on?
1$:     ld      a,b
        call    bit_of
        jr      z,2$
        ld      a,(hl)
        cp      c
        jr      z,start
2$:     call    next_chan
        jr      nz,1$
3$:     ld      a,b             ; a free one?
        call    bit_of
        jr      z,start
        call    next_chan
        jr      nz,3$
        ; all are busy: the lowest priority, of those the oldest
        ld      hl,#chans+1
        ld      d,#0xff         ; the best's priority
        ld      b,#0            ; which it is
4$:     ld      a,(hl)
        cp      d
        jr      c,5$
        jr      nz,6$
        push    hl              ; the same: how old?
        push    de
        inc     hl
        ld      a,(clock)
        sub     (hl)
        ld      d,a
        ld      a,(oldest)
        cp      d
        pop     de
        pop     hl
        jr      nc,6$
5$:     ld      d,(hl)
        ld      b,e
        inc     hl
        ld      a,(clock)
        sub     (hl)
        ld      (oldest),a
        dec     hl
6$:     call    next_chan
        jr      nz,4$
        ld      a,(clock+3)
        cp      d
        ret     c               ; all are more important than this one
        ld      e,b
        ld      a,e
        add     a,a
        add     a,a
        ld      l,a
        ld      h,#0
        push    de
        ld      de,#chans
        add     hl,de
        pop     de

start:                          ; on channel E, whose record is HL
        ld      (hl),c
        inc     hl
        ld      a,(clock+3)
        ld      (hl),a
        inc     hl
        ld      a,(clock)
        inc     a
        ld      (clock),a
        ld      (hl),a
        ld      a,#0xff
        call    bit_of
        ld      c,a             ; its bit
        ld      hl,#used
        or      (hl)
        ld      (hl),a
        ld      b,e
        bit     3,c
        jr      z,1$
        xor     a
        ld      (marked),a
1$:     ld      a,c
        or      #0x80
        ld      e,a
        ld      d,#0            ; off
        call    wb
        ld      a,b
        add     a,#8
        ld      d,a
        ld      e,1(ix)         ; level and sides
        call    wb
        ld      a,b
        add     a,#0x10
        ld      d,a
        ld      e,2(ix)         ; from
        call    wb
        ld      a,b
        add     a,#0x18
        ld      d,a
        ld      e,3(ix)
        call    wb
        ld      a,b
        add     a,#0x20
        ld      d,a
        ld      e,4(ix)         ; to
        call    wb
        ld      a,b
        add     a,#0x28
        ld      d,a
        ld      e,5(ix)
        call    wb
        ld      d,#0x1c         ; its flag down
        ld      e,c
        call    wa
        ld      d,#0
        ld      e,c
        call    wb
        ld      de,#0x1c00
        jp      wa

oldest  = clock+4

entry:  ld      l,a             ; IX: effect A's six bytes
        ld      h,#0
        add     hl,hl
        ld      e,l
        ld      d,h
        add     hl,hl
        add     hl,de
        ld      de,#effects
        add     hl,de
        push    hl
        pop     ix
        ret

bit_of: push    hl              ; A and channel E's bit; Z if it is clear
        ld      hl,#bits
        ld      d,#0
        add     hl,de
        and     (hl)
        pop     hl
        ret
bits:   .db     1,2,4,8

next_chan:                      ; the next channel's record; Z after the last (E is 0 again, HL the first's)
        inc     hl
        inc     hl
        inc     hl
        inc     hl
        inc     e
        ld      a,e
        cp      #4
        ret     nz
        ld      e,#0
        push    de
        ld      de,#-16
        add     hl,de
        pop     de
        xor     a
        ret

        .include "tables.inc"
