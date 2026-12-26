# The A500 version (OCS, 68000, 512 KB Chip RAM and 512 KB more): its own front end around the A1200 version's game
# logic, levels and music. See docs/a500.md.
#
#   make                        build/fireblade500.adf, the game's disk
#   make test FREEZE=300 STAGE=7   a disk that plays an input script from that stage and freezes at that tick
CC      = m68k-linux-gnu-gcc
LD      = m68k-linux-gnu-ld
OBJCOPY = m68k-linux-gnu-objcopy
ROOT    = ..
B       = build
GAME    = $(ROOT)/game
AMIGA   = $(ROOT)/amiga
LOADER_SECTORS = 6
# (main.c and game.c are each compiled whole, with the *.inc.c they include)
PARTS   = $(wildcard src/*.h src/*.inc.c $(GAME)/*.h $(AMIGA)/*.h $(AMIGA)/*.inc.c)
GAME_C  = $(GAME)/game.c $(wildcard $(GAME)/*.h $(GAME)/*.inc.c)
CFLAGS  = $(XCFLAGS) -m68000 -mstrict-align -O2 -fomit-frame-pointer -ffreestanding -fno-builtin -fno-pic -fno-common -fno-store-merging \
          -fno-asynchronous-unwind-tables -Wall -Wno-unused-function -Wno-array-bounds -Isrc -I$(GAME) -I$(AMIGA) -I$(ROOT)/tools/testing -I$(B) -I$(B)/pics -DLOADER_SECTORS=$(LOADER_SECTORS) \
          -DFILE_SECTORS=$(FILE_SECTORS)
# GCC 13 joins two byte reads into a word read that may be at an odd address, which stops a 68000 (-mstrict-align doesn't
# keep it from doing that). Its bswap pass does it: off for the files with such reads, and the others are checked.
NOJOIN  = -fno-expensive-optimizations
JOINCHK = -fdump-tree-bswap=$@.bswap
JOINED  = @if grep "load in target" $@.bswap; then echo "$<: byte reads joined, see NOJOIN"; rm $@; exit 1; fi
FREEZE ?= 300
STAGE  ?= 4
INPUTS ?= $(ROOT)/tools/testing/inputs/boss.txt
ASSETS  = $(wildcard $(ROOT)/levels/* $(ROOT)/levels/rooms/*) $(wildcard $(ROOT)/art/kaela/*.png) $(wildcard $(ROOT)/art/tiles/*.png) \
          $(wildcard $(ROOT)/art/backdrops/*) $(wildcard $(ROOT)/art/mobs/*.png) $(wildcard $(ROOT)/art/hud/*) \
          $(wildcard $(ROOT)/art/gates/*.png) $(wildcard $(ROOT)/art/fx/*) $(wildcard $(ROOT)/audio/music/*.mod) \
          $(wildcard $(ROOT)/audio/sfx/*.raw) $(wildcard $(ROOT)/tools/assets/*.py)
THEMES  = village forest cave mountain city ice keep card
OBJS    = $(B)/start.o $(B)/lib.o $(B)/disk.o $(B)/game.o $(B)/mod.o $(B)/inflate500.o $(B)/inflate_run.o $(B)/level_data.o \
          $(B)/gfx500.o $(B)/audio_data.o
PICS    = T00 C01 C02 C03 C04 C05 C06 C07 C08 C09 C10 C11 C12 C13 C14 C15 C16 C17 C18 C19 C20 C21 C22
FILE_SECTORS = 104
# the files, in the order of main.c's F_* (after the game's image, file 0; the pictures as level_data.c's cut_names), and
# what each disk has of them: the first the story up to the cave's end, the second the rest
FILES   = $(B)/FB.audio $(B)/kaela0.bin $(B)/kaela1.bin $(B)/kaela2.bin $(THEMES:%=$(B)/r_%.bin) \
          $(B)/pics/map.bin $(PICS:%=$(B)/pics/%.bin)
DISK1   = FB.audio kaela0 kaela1 r_village r_forest r_cave r_card map T00 C01 C02 C03 C04 C05 C06 C07 C08 C09 C21
DISK2   = kaela1 kaela2 r_mountain r_city r_ice r_keep r_card map C10 C11 C12 C13 C14 C15 C16 C17 C18 C19 C20 C22
on      = $(foreach f,$(FILES),$(if $(filter $(patsubst %.bin,%,$(notdir $(f))),$(1)),$(f),-))

all: $(B)/fireblade500.adf $(B)/fireblade500-2.adf

# the levels' and sounds' data are the A1200 build's
$(B)/level_data.c $(B)/audio_data.S &: $(ASSETS)
	@mkdir -p $(B)
	python3 $(ROOT)/tools/assets/build_assets.py --amiga $(B)

$(B)/gfx500.c $(B)/gfx500.h &: $(ASSETS) tools/build_a500.py
	@mkdir -p $(B)
	python3 tools/build_a500.py $(B)

$(B)/boot.bin: src/boot.S
	$(CC) -m68000 -DLOADER_SECTORS=$(LOADER_SECTORS) -c $< -o $(B)/boot.o
	$(OBJCOPY) -O binary $(B)/boot.o $@

$(B)/loader.bin: src/loader.c src/loader_start.S src/disk.c src/disk.h src/boot.h src/loader.ld
	$(CC) -m68000 -c src/loader_start.S -o $(B)/loader_start.o
	$(CC) $(CFLAGS) $(NOJOIN) -mpcrel -c src/loader.c -o $(B)/loader.o
	$(CC) $(CFLAGS) -Os -mpcrel -c src/disk.c -o $(B)/disk_pc.o
	$(LD) -T src/loader.ld -o $(B)/loader.elf $(B)/loader_start.o $(B)/loader.o $(B)/disk_pc.o
	$(OBJCOPY) -O binary $(B)/loader.elf $@

$(B)/lib.o: $(GAME)/m68000.S
	@mkdir -p $(B)
	$(CC) -m68000 -c $< -o $@
$(B)/start.o $(B)/inflate_run.o: $(B)/%.o: src/%.S
	@mkdir -p $(B)
	$(CC) -m68000 -c $< -o $@
$(B)/game.o: $(GAME_C)
	$(CC) $(CFLAGS) $(JOINCHK) -c $< -o $@
	$(JOINED)
$(B)/mod.o: $(AMIGA)/mod.c $(AMIGA)/mod.h $(AMIGA)/amiga.h
	$(CC) $(CFLAGS) $(NOJOIN) -c $< -o $@
$(B)/inflate500.o: src/inflate500.c $(AMIGA)/amiga.h
	$(CC) $(CFLAGS) $(JOINCHK) -c $< -o $@
	$(JOINED)
$(B)/disk.o: src/disk.c src/disk.h
	$(CC) $(CFLAGS) $(JOINCHK) -c $< -o $@
	$(JOINED)
$(B)/audio_data.o: $(B)/audio_data.S
	$(CC) -m68000 -c $< -o $@
$(B)/level_data.o $(B)/gfx500.o: $(B)/%.o: $(B)/%.c $(B)/gfx500.h
	$(CC) $(CFLAGS) -c $< -o $@
$(B)/main.o: src/main.c $(PARTS) $(B)/gfx500.h $(B)/pics/map500.h
	$(CC) $(CFLAGS) $(JOINCHK) -c $< -o $@
	$(JOINED)
$(B)/main_test.o: src/main.c $(PARTS) $(B)/gfx500.h $(B)/pics/map500.h $(B)/test_inputs.h
	$(CC) $(CFLAGS) $(JOINCHK) -DFIREBLADE_TEST -c $< -o $@
	$(JOINED)
$(B)/test_inputs.h: $(INPUTS) FORCE
	@mkdir -p $(B)
	awk -v f=$(FREEZE) '/^[0-9]/ { if (f !~ /:/ && n > f) exit; n += $$1 } 1' $< > $(B)/test_inputs.txt
	python3 $(ROOT)/tools/testing/inputs2c.py $(B)/test_inputs.txt $@ $(FREEZE) $(STAGE)
	sed -i 's/const long/const short/' $@

$(B)/fireblade500.elf: $(OBJS) $(B)/main.o
	$(LD) -T $(AMIGA)/link.ld --emit-relocs -o $@ $^
$(B)/test.elf: $(OBJS) $(B)/main_test.o
	$(LD) -T $(AMIGA)/link.ld --emit-relocs -o $@ $^

$(B)/%.adf: $(B)/%.elf $(B)/boot.bin $(B)/loader.bin tools/mkdisk.py $(FILES)
	python3 tools/mkdisk.py $@ --boot $(B)/boot.bin --loader $(B)/loader.bin --loader-sectors $(LOADER_SECTORS) \
	    --buffer $(FILE_SECTORS) --image $< $(call on,$(DISK1))
# a test disk has every region but only the title's picture and those a level can stop for
TESTDISK = FB.audio kaela0 kaela1 kaela2 $(THEMES:%=r_%) T00 C08 C21 C22
$(B)/test.adf: $(B)/test.elf $(B)/boot.bin $(B)/loader.bin tools/mkdisk.py $(FILES)
	python3 tools/mkdisk.py $@ --boot $(B)/boot.bin --loader $(B)/loader.bin --loader-sectors $(LOADER_SECTORS) \
	    --buffer $(FILE_SECTORS) --image $< $(call on,$(TESTDISK))
$(B)/fireblade500-2.adf: tools/mkdisk.py $(FILES)
	python3 tools/mkdisk.py $@ --disk 2 --buffer $(FILE_SECTORS) --loader-sectors $(LOADER_SECTORS) - $(call on,$(DISK2))

$(B)/FB.audio $(B)/kaela0.bin $(B)/kaela1.bin $(B)/kaela2.bin $(THEMES:%=$(B)/r_%.bin): $(B)/gfx500.c $(B)/level_data.c

$(B)/pics/map500.h $(B)/pics/map.bin $(PICS:%=$(B)/pics/%.bin) &: tools/pictures.py $(ROOT)/tools/assets/cutscenes.py \
    $(wildcard $(ROOT)/art/cuts/*.png) $(wildcard $(ROOT)/art/title/*.png) $(ROOT)/art/map/map.png $(ROOT)/art/map/path.json
	python3 tools/pictures.py $(B)/pics


test: $(B)/test.adf

clean:
	rm -rf $(B)
FORCE:
.PHONY: all test clean FORCE
.SECONDARY:
