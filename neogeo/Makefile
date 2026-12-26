# The Neo Geo arcade version: its own front end around the shared game logic and levels, its own system ROM, sound program
# and art. See docs/neogeo.md.
#
#   make                           build/dist: the ROM sets and all that MAME needs to play them
#   make run                       ...played in MAME here
#   make test                      the bot's playing of every stage, there and on this machine: see tools/check.py
CC      = m68k-linux-gnu-gcc
LD      = m68k-linux-gnu-ld
OBJCOPY = m68k-linux-gnu-objcopy
ROOT    = ..
B       = build
GAME    = $(ROOT)/game
# (main.c and game.c are each compiled whole, with the *.inc.c they include)
PARTS   = $(wildcard src/*.inc.c) system/neogeo.h $(GAME)/game.h
GAME_C  = $(GAME)/game.c $(wildcard $(GAME)/*.h $(GAME)/*.inc.c)
CFLAGS  = $(XCFLAGS) -m68000 -mstrict-align -O2 -fomit-frame-pointer -ffreestanding -fno-builtin -fno-pic -fno-common -fno-store-merging \
          -fno-asynchronous-unwind-tables -fdata-sections -Wall -Wno-unused-function -Wno-array-bounds -Isystem -I$(GAME) -I$(B)
# (GCC joins byte reads into word reads at odd addresses, which stops a 68000: see a500/Makefile)
JOINCHK = -fdump-tree-bswap=$@.bswap
JOINED  = @if grep "load in target" $@.bswap; then echo "$<: byte reads joined"; rm $@; exit 1; fi
LEVELS  = $(wildcard $(ROOT)/levels/* $(ROOT)/levels/rooms/* $(ROOT)/tools/assets/*.py)
ART     = $(wildcard $(ROOT)/art/kaela/*.png $(ROOT)/art/tiles/*.png $(ROOT)/art/tiles/kits/*.png $(ROOT)/art/backdrops/painted/*/* \
          $(ROOT)/art/mobs/*.png $(ROOT)/art/mobs/*.json $(ROOT)/art/hud/* $(ROOT)/art/gates/*.png $(ROOT)/art/fx/* $(ROOT)/art/cuts/*.png \
          $(ROOT)/art/title/*.png $(ROOT)/art/map/* $(ROOT)/art/common/*.png $(ROOT)/art/backdrops/*.json)
AUDIO   = $(wildcard $(ROOT)/audio/music/*.mod $(ROOT)/audio/source/sfx/*.wav $(ROOT)/audio/sfx/*.wav)
OBJS    = $(B)/start.o $(B)/lib.o $(B)/game.o $(B)/level_data.o $(B)/gfx.o
CHIPS   = $(B)/gfx.c $(B)/sound.h $(B)/system.bin tools/pack.py

all: $(B)/dist/hash/neogeo.xml

$(B)/level_data.c: $(LEVELS)
	@mkdir -p $(B)
	python3 $(ROOT)/tools/assets/build_assets.py --levels $(B)
$(B)/gfx.c $(B)/gfx.h &: $(ART) $(LEVELS) $(wildcard tools/*art*.py)
	@mkdir -p $(B)
	python3 tools/build_art.py $(B)
$(B)/sound.h: $(AUDIO) sound/driver.s tools/build_sound.py $(wildcard tools/snd_*)
	@mkdir -p $(B)
	python3 tools/build_sound.py $(B)

$(B)/start.o: src/start.S
	@mkdir -p $(B)
	$(CC) -m68000 -c $< -o $@
$(B)/system_start.o: system/start.S
	@mkdir -p $(B)
	$(CC) -m68000 -c $< -o $@
$(B)/lib.o: $(GAME)/m68000.S
	@mkdir -p $(B)
	$(CC) -m68000 -c $< -o $@
$(B)/game.o: $(GAME_C)
	@mkdir -p $(B)
	$(CC) $(CFLAGS) $(JOINCHK) -c $< -o $@
	$(JOINED)
$(B)/level_data.o $(B)/gfx.o: $(B)/%.o: $(B)/%.c $(B)/gfx.h
	$(CC) $(CFLAGS) -c $< -o $@
$(B)/main.o: src/main.c $(PARTS) $(B)/gfx.h $(B)/sound.h
	$(CC) $(CFLAGS) $(JOINCHK) -c $< -o $@
	$(JOINED)
$(B)/main_test.o: src/main.c $(PARTS) $(B)/gfx.h $(B)/sound.h
	$(CC) $(CFLAGS) $(JOINCHK) -DFIREBLADE_TEST -I$(ROOT)/tools/testing -c $< -o $@
	$(JOINED)
$(B)/system.o: system/system.c system/neogeo.h $(B)/gfx.h
	$(CC) $(CFLAGS) $(JOINCHK) -c $< -o $@
	$(JOINED)
$(B)/system.bin: $(B)/system_start.o $(B)/system.o $(B)/lib.o $(B)/gfx.o system/system.ld
	$(LD) -T system/system.ld --gc-sections -o $(B)/system.elf $(B)/system_start.o $(B)/system.o $(B)/lib.o $(B)/gfx.o
	$(OBJCOPY) -O binary $(B)/system.elf $@

$(B)/fireblade.elf: $(OBJS) $(B)/main.o src/cart.ld
	$(LD) -T src/cart.ld --gc-sections -Map $(B)/fireblade.map -o $@ $(OBJS) $(B)/main.o
# one program for each test, from its script made into C (tools/check.py): build/test/NAME.elf
$(B)/test/%.elf: $(B)/test/%.c $(OBJS) $(B)/main_test.o src/cart.ld
	$(CC) $(CFLAGS) -c $< -o $(@:.elf=.o)
	$(LD) -T src/cart.ld --gc-sections -o $@ $(OBJS) $(B)/main_test.o $(@:.elf=.o)
$(B)/%.bin: $(B)/%.elf
	$(OBJCOPY) -O binary $< $@

$(B)/dist/hash/neogeo.xml: $(B)/fireblade.bin $(CHIPS) $(wildcard play/* play/ctrlr/*)
	python3 tools/pack.py $(B)/dist --program $< --system $(B)/system.bin --build $(B)
run: all
	$(B)/dist/play.command
test: all $(B)/main_test.o $(B)/level_data.c
	tools/check.py

clean:
	rm -rf $(B)
.PHONY: all run test clean
.SECONDARY:
