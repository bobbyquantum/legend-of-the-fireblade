# Cutscene pictures

`Cxx.png` are the story cards' pictures; `python3 tools/assets/cutscenes.py` turns them (and the title, `art/title`) into the
320x160 panels of every version. Which card shows which is in `CARD_CUTS` there.

Kaela wears what she wears in the game: steel pauldrons, chest plate, bracers and knee guards, a red sash, brown boots.
All of them are in one style, and so is the title (`T01`; `T03` is the arcade's, with more sky). In C01 (training
at home) and C20 (rebuilding the town) she wears village clothes on purpose: a cream shirt, red skirt, brown boots.

- Made with ElevenLabs, GPT Image 2.6 Sunburst, 2:1, 1K, **low** quality (enough for 320x160), with `art/kaela/src/move.png`
  as the reference image (C09, C20: the C18 picture, for Neve and
  the warlock; C01: the C03 picture, for the elder; C02: the C04 picture, for the orc chief). A 2:1 picture is only scaled; others have their black bars trimmed first.
- Prompt: "A single full-bleed cutscene illustration, NOT a sprite sheet. The heroine is exactly the same woman as in the
  reference image, wearing exactly the same outfit: long wild red-orange hair, gunmetal steel pauldrons, steel chest plate
  top with bare midriff, steel bracers, brown leather belt, red cloth sash loincloth, bare thighs, steel knee guards, tall
  brown boots. No trousers, no cape, no fur, no jerkin." + "STYLE: 16-bit Amiga-era game intro artwork, hand-pixelled look
  with careful dithering ... No text, no letters, no logo, no border, no black bars, no UI." + "SCENE: ...".
- Until C08 she has only the wooden sword (say so in the prompt); from C17 she has the Frostbite dagger too.
- Seen from behind (C12, C14), ask for the sash as "a long wide red skirt-like cloth" at the back.
- Neve and the warlock are described as their boss sprites look: black hooded cloak over a grey dress; dark red and gold
  robes, long white hair and beard.
- People get sunk into floors, cut off by ledges or given a third hand unless told otherwise: ask for the whole body on top of
  the ground with a shadow, nothing in front of the legs, and say what each hand holds. Look at each picture at full size.
- Painted by hand afterwards: C18's sword hand (half a glove), C02's spear (its orc had three hands), C20's hammer.
