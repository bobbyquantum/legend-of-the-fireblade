# The Amiga 1200 version: stock m68k-linux-gnu-gcc used freestanding, linked at address 0
# with relocations kept, then converted to an AmigaDOS hunk executable.
#
#   make                  build/fireblade       the game executable
#   make adf              build/fireblade.adf   bootable disk
#   make test FREEZE=245  build/fireblade_test.adf: plays tools/testing/inputs/full_run.txt,
#                         freezes at that tick and shows a raster-time bar
#   make test FREEZE=300 STAGE=3   starts at campaign stage 3 and plays
#                         tools/testing/inputs/boss.txt instead (REGIONS="keep ice": the regions on its disk)
CC      = m68k-linux-gnu-gcc
LD      = m68k-linux-gnu-ld
CFLAGS  = $(XCFLAGS) -m68020 -O2 -fomit-frame-pointer -ffreestanding -fno-builtin -fno-pic \
          -fno-common -fno-asynchronous-unwind-tables -Wall -I$(GAME) -I$(AMIGA) -Isrc -Ibuild
ROOT    = ..
GAME    = $(ROOT)/game
AMIGA   = $(ROOT)/amiga
B       = build
FREEZE ?= 245
STAGE ?= 0
TEST_INPUTS = $(if $(INPUTS),$(INPUTS),$(TEST_INPUTS_DEF))
TEST_INPUTS_DEF = $(if $(filter 0,$(STAGE)),$(ROOT)/tools/testing/inputs/full_run.txt,$(ROOT)/tools/testing/inputs/boss.txt)
LIBGCC := $(shell $(CC) -m68020 -print-libgcc-file-name)

ASSETS  = $(wildcard $(ROOT)/tools/assets/*.py $(ROOT)/levels/* $(ROOT)/levels/rooms/* $(ROOT)/art/common/*.png \
          $(ROOT)/art/kaela/*.png $(ROOT)/art/mobs/* $(ROOT)/art/tiles/*.png $(ROOT)/art/backdrops/* $(ROOT)/art/map/* \
          $(ROOT)/art/hud/* $(ROOT)/art/gates/*.png $(ROOT)/art/fx/* $(ROOT)/audio/music/*.mod $(ROOT)/audio/sfx/*.raw)
INFLATE = $(B)/inflate.o $(B)/inflate_codes.o
PICS_O  = $(B)/pic.o $(B)/picshow.o $(B)/pic_tables.o $(B)/picrow.o $(B)/picsmooth.o $(B)/picline.o
# (main.c and game.c are each compiled whole, with the *.inc.c they include)
PARTS   = $(wildcard src/*.h src/*.inc.c $(GAME)/*.h $(AMIGA)/*.h $(AMIGA)/*.inc.c)
GAME_C  = $(GAME)/game.c $(wildcard $(GAME)/*.h $(GAME)/*.inc.c)
# (in this order, the front end's main.o or main_test.o after start.o: the start-up code comes first in the image)
OBJS    = $(B)/game.o $(B)/mod.o $(B)/lz.o $(INFLATE) $(B)/chunky.o $(PICS_O) $(B)/interrupts.o $(B)/kaela.o $(B)/level_data.o $(B)/gfx_data.o $(B)/audio_data.o

all: $(B)/fireblade

$(B)/level_data.c $(B)/gfx_data.c $(B)/audio_data.S &: $(ASSETS)
	@mkdir -p $(B)
	python3 $(ROOT)/tools/assets/build_assets.py --amiga $(B)

$(B)/mod.o: $(AMIGA)/mod.c $(AMIGA)/mod.h $(AMIGA)/amiga.h
	$(CC) $(CFLAGS) -c $< -o $@

$(B)/audio_data.o: $(B)/audio_data.S
	$(CC) -m68020 -c $< -o $@

# -Os: a third smaller than -O2 (19 KB, which the full disk needs) and no slower from Chip RAM.
$(B)/game.o: $(GAME_C)
	$(CC) $(CFLAGS) -Os -c $< -o $@

$(B)/%_data.o: $(B)/%_data.c $(GAME)/game.h
	$(CC) $(CFLAGS) -c $< -o $@

$(B)/main.o: src/main.c $(PARTS)
	$(CC) $(CFLAGS) -c $< -o $@

$(B)/main_test.o: src/main.c $(PARTS) $(B)/test_inputs.h
	$(CC) $(CFLAGS) -DFIREBLADE_TEST -c $< -o $@

$(B)/fireblade.elf: $(B)/start.o $(B)/main.o $(OBJS) $(AMIGA)/link.ld
	$(LD) -T $(AMIGA)/link.ld --emit-relocs -o $@ $(B)/start.o $(B)/main.o $(OBJS) $(LIBGCC)

$(B)/fireblade_test.elf: $(B)/start.o $(B)/main_test.o $(OBJS) $(AMIGA)/link.ld
	$(LD) -T $(AMIGA)/link.ld --emit-relocs -o $@ $(B)/start.o $(B)/main_test.o $(OBJS) $(LIBGCC)

$(B)/inflate.o: src/inflate.c $(AMIGA)/amiga.h
	$(CC) $(CFLAGS) -c $< -o $@

$(B)/pic.o $(B)/picshow.o $(B)/pic_tables.o: $(B)/%.o: src/%.c src/pic.h src/picmodel.h
	$(CC) $(CFLAGS) -c $< -o $@

# the story's pictures and the map
$(B)/FB.pics: $(ROOT)/tools/assets/cutscenes.py $(ROOT)/tools/assets/pic.py $(ROOT)/tools/assets/picenc.c src/pic.c src/pic_tables.c \
    $(wildcard $(ROOT)/art/cuts/*.png $(ROOT)/art/title/*.png) $(ROOT)/art/map/map_true.png
	python3 $(ROOT)/tools/assets/cutscenes.py --amiga $(B)

$(B)/lz.o: src/lz.c $(AMIGA)/amiga.h
	$(CC) $(CFLAGS) -c $< -o $@

$(B)/%.o: src/%.S
	@mkdir -p $(B)
	$(CC) -m68020 -c $< -o $@

# What the disk starts is a small loader; the game itself is packed in FB.game (tools/disk/crunch.py).
$(B)/loader.elf: $(B)/start.o $(B)/loader.o $(INFLATE) $(AMIGA)/link.ld
	$(LD) -T $(AMIGA)/link.ld --emit-relocs -o $@ $(B)/start.o $(B)/loader.o $(INFLATE)

$(B)/loader.o: src/loader.c $(AMIGA)/amiga.h
	$(CC) $(CFLAGS) -c $< -o $@

$(B)/fireblade: $(B)/loader.elf $(B)/FB.game $(ROOT)/tools/disk/elf2hunk.py
	python3 $(ROOT)/tools/disk/elf2hunk.py $< $@

$(B)/FB.game: $(B)/fireblade.elf $(ROOT)/tools/disk/crunch.py $(ROOT)/tools/disk/elf2hunk.py
	python3 $(ROOT)/tools/disk/crunch.py $< $@

$(B)/test/FB.game: $(B)/fireblade_test.elf $(ROOT)/tools/disk/crunch.py $(ROOT)/tools/disk/elf2hunk.py
	@mkdir -p $(B)/test
	python3 $(ROOT)/tools/disk/crunch.py $< $@

$(B)/test_inputs.h: $(TEST_INPUTS) FORCE
	@mkdir -p $(B)
	python3 $(ROOT)/tools/testing/inputs2c.py $< $@ $(FREEZE) $(STAGE)

adf: $(B)/fireblade $(B)/FB.pics
	python3 $(ROOT)/tools/disk/make_adf.py $(B)/fireblade.adf $(B)/fireblade $(B)/FB.*

# (with long inputs the test program can be too big for the disk: then name fewer regions, or PICS= for no pictures)
REGIONS ?= village forest cave mountain city ice keep
PICS ?= $(B)/FB.pics
test: $(B)/test/FB.game $(B)/fireblade $(PICS)
	python3 $(ROOT)/tools/disk/make_adf.py $(B)/fireblade_test.adf $(B)/fireblade $(B)/test/FB.game $(B)/FB.audio $(B)/FB.card $(PICS) $(REGIONS:%=$(B)/FB.%)

clean:
	rm -rf build

FORCE:
.PHONY: all adf test clean FORCE

.SECONDARY:
