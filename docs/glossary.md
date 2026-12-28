# Glossary

Terms used in this repo's docs and code. See [architecture.md](architecture.md) for how they fit
together and [address-reference.md](address-reference.md) for the numbers.

| Term | Meaning |
|---|---|
| **573**, **System 573** | Konami's arcade hardware for DDR 1st through EXTREME: a PlayStation-based board (MIPS R3000 CPU, PlayStation GPU and MDEC) with a CD drive, onboard flash, a PC card slot, a backup/RTC chip and a security cassette slot |
| **5thMIX** | DanceDanceRevolution 5thMIX. The version here is **GCA27 JAA** (game code GCA27, Japan, version A), from the user's CD |
| **1st PASS** | 5thMIX's operator unlock: a password entered in a hidden test-menu screen that opens nine songs and hidden characters. See [unlocks.md](unlocks.md) |
| **Unlock index** | The u16 at offset `0x1c` of a song's database record: 1-9 for the 1st PASS songs, 0 for the rest |
| **Unlock mask** | The u32 at `0x801213ac` in the backup-saved operator settings; bit *n*−1 opens unlock index *n*. A full pass is `0x1ff` |
| **Getter** | `FUN_8009bea0`, the one function that reads the unlock mask; `unlock.py` makes it return `0x1ff` |
| **Select Music**, **song wheel** | The song selection screen. 5thMIX's is a circular wheel moved with the cabinet's select buttons |
| **Limit** | The Select Music timer length in frames (stock `0x4b0` = 1,200 = 20 s at 60 fps) |
| **Frame counter** | The u32 at `0x800d8c7c`, frames since the current screen opened |
| **Event mode** | An operator setting (flag `0x800d8c9b`) that, among other things, freezes the Select Music timer. `--freeze` borrows only that part |
| **Session state** | The game's top-level state number (Select Music is state 3), stored at `0x800ebb60` |
| **Intro hold** | The time while Select Music slides in (about 2.7 s), when the counter doesn't advance; why the stock timer really lasts about 22.7 s |
| **FUN_xxxxxxxx** | Ghidra-style name for the function starting at that address |
| **Immediate** | The 16-bit constant inside a MIPS instruction (for example the `0x4b0` in `li v0, 0x4b0`) |
| **`li`, `lui`, `lw`, `lb`, `slti`, `addiu`, `nop`, `jal`** | MIPS instructions: load immediate, load upper immediate, load word, load byte, set-if-less-than immediate, add immediate, no operation, jump and link (call) |
| **GAME.DAT** | The 16 MB onboard flash image on the 5thMIX CD: the boot shell, the game program, a compressed file system and `checksum.dat`. Installed into the onboard flash |
| **CARD.DAT** | The 32 MB PC card image on the 5thMIX CD. Installed onto the PC card in slot 2 |
| **5G**, **5C** | The SuperDisc's names for 5thMIX's onboard and card images (`IN/5G`, `IN/5C`); this disc uses the same names |
| **Onboard flash** | The flash chips on the 573 board that hold the installed game. The boot screen and the installer list them as 31M ... 27H |
| **PC card**, **PCCARD2** | The 32 MB flash card in slot 2 that holds the rest of 5thMIX's data |
| **Flash boot shell**, **boot shell** | The small program at the start of the onboard flash that the BIOS runs with DIP 4 ON; it shows the CHECKSUM screen and starts the game. 5thMIX's enforces `checksum.dat` |
| **checksum.dat**, **boot/checksum.dat** | 8 KB at `GAME.DAT` `0xFE0000`: one 16-bit sum per lane per 128 KB block, plus a self check |
| **Block** | A 128 KB (`0x20000`) unit of the flash image; 128 onboard blocks (`0x00..0x7f`) |
| **Lane** | Even bytes (lane 0) or odd bytes (lane 1) of a block, summed separately |
| **Reseal** | Recompute `checksum.dat` after a patch so the boot shell's check passes |
| **CHECKSUM screen** | The boot screen that lists each flash chip and the PC card as OK or BAD |
| **ERROR 177** | "Checksum error ... reinstall CD-ROM": the boot shell found a block that doesn't match `checksum.dat` |
| **ERROR 113** | "Disc device initialization failed": the SuperDisc installer couldn't open its default image |
| **ERROR 151** | "File not found": the installer couldn't open an image file |
| **PS-X EXE** | The PlayStation executable format: a 2 KB header (magic, entry, load address, size), then the program. Both the game program and the installer are PS-X EXEs |
| **PSX.EXE** | The boot file the 573's BIOS runs from a CD. On the 5thMIX CD it's 5thMIX's own installer; on the SuperDisc DVD (and this disc) it's the SuperDisc installer. `QSY.DXD`, `SSW.BXF`, `TSV.AXG` are other boot names some BIOSes and boards look for |
| **DDR SuperDisc** | A community-made DVD that installs many 573 mixes (13 menu entries) from one menu. This repo uses only its installer program |
| **Installer disc** | A disc that boots into an installer, writes the flash and card, then serves as the game's CD |
| **Graphical menu** | DDRShine's replacement for the SuperDisc's text menu: a small MIPS program with pictures and an MDEC background video, in `MENU.BIN` on the disc; a stub in PSX.EXE loads it to `0x80220000`. `--text-menu` leaves Konami's text menu |
| **MDEC** | The PlayStation's motion decoder (the hardware JPEG-style decoder), used for the menu's background video |
| **VRAM** | The GPU's 1 MB frame buffer and texture memory |
| **DIP switch 4** | OFF: boot from the CD (installers). ON: boot from the onboard flash (the installed game) |
| **TEST button** | Opens the operator test menu. Held at power-on, it clears the backup memory |
| **Backup memory**, **RTC**, **M48T58** | The 573's battery-backed timekeeper chip, an M48T58: 8 KB of RAM (settings, scores, the unlock mask) plus a clock |
| **DS1225AB** | A Dallas 8 KB nonvolatile SRAM with no clock. Fitted in place of the M48T58 on some cabinets, including the author's. How 5thMIX behaves with it is untested ([faq.md](faq.md#my-cabinet-has-a-ds1225ab-instead-of-the-m48t58-does-that-matter)) |
| **Security cassette** | The game-specific security device plugged into the 573. MAME's 5thMIX driver needs its dump; this project doesn't have it and doesn't bypass it |
| **Digital I/O board** | The 573 add-on board that decodes and plays the game's digital audio (the encrypted files in `DAT`). 5thMIX needs it |
| **mdb**, **mdb.bin** | The song database in the flash file system (`data/mdb/mdb.bin`), 48 bytes per song |
| **DAT folder** | The folder on the 5thMIX CD (251 files) that the game reads at run time |
| **NOW LOADING** | The boot screen where 5thMIX loads data from the CD's `DAT` folder |
| **ISO 9660** | The CD file system. Level 1 = 8.3 names |
| **LBA** | Logical block address: a sector number on the disc |
| **MODE1/2352**, **raw sector** | A CD data sector stored whole: sync, header, 2048 user bytes, EDC and ECC |
| **MODE1/2048**, **.iso** | Only the 2048 user bytes per sector |
| **EDC** | Error detection code: a CRC-32 in each raw MODE1 sector |
| **ECC** | Error correction code: the P and Q Reed-Solomon parity in each raw MODE1 sector |
| **.bin/.cue** | A raw CD image and its text description of the tracks |
| **CHD** | MAME's compressed disc image format, made with `chdman createcd` |
| **MAME** | The arcade emulator used for every test, built per DDRShine's instructions |
| **`ksys573`** | The MAME executable built for the System 573 driver only |
| **`ddrshine` machine** | DDRShine's MAME machine: System 573 with digital I/O, a 32 MB PC card in slot 2, and no security cassette, so installer discs can be tested |
| **`ddr5m`** | MAME's driver for DDR 5thMIX. It needs the security cassette's dump |
| **Autoboot script** | A Lua script MAME runs at start-up (`-autoboot_script`); the test harnesses press buttons and take snapshots with it |
| **Contact sheet** | A grid of snapshots (`install_sheet.png`, `boot_sheet.png`, `sheet.png`) made by the test harnesses |
| **DDRShine** | The author's larger 573 project, where the flash format, checksums, SuperDisc installer and MAME machine were worked out. Several tools here are copies from it |
| **RemyWiki** | The DDR community wiki; the source for the 1st PASS song list and password |
