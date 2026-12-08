English patch for Machi-ing Maker 3 x Tousouchuu (PSP, ULJS00242)
"City Maker 3 x On the Run"

You need three files in one folder:
  1. the translation, one of these two (the same for every system; do not unpack):
       mm3t-english-data.zip        the translation alone: the game as it was made, in English
       mm3t-english-data-plus.zip   the translation, plus town information the game never showed:
                                    a second bubble on buildings (happiness, what a home requires,
                                    jobs, opening hours), extra Town Info figures, and more
  2. mm3t-english-patcher      the program for your system (.exe on Windows)
  3. your own ISO of the original Japanese game
Nothing is installed. A newer translation only needs a newer translation file.
To change edition later, patch your original ISO again with the other file.

Windows:  drag your ISO onto mm3t-english-patcher.exe
          (or double-click the program and drag the ISO into the window, then press Enter).
          If Windows shows "Windows protected your PC", choose More info > Run anyway:
          the program is not signed.
macOS:    the first time, right-click the program and choose Open (it is not signed);
          then drag your ISO into the window and press Enter.
          Built for Apple-silicon Macs.
Linux:    ./mm3t-english-patcher /path/to/game.iso

After about a minute the English game is next to your ISO, named like it with "-patched"
at the end, for example "My Game-patched.iso". Your original file is not changed.
Working files are kept in a temporary folder and removed when the program ends.

Play it in PPSSPP, or on a PSP with custom firmware (copy it to the ISO folder of the
memory stick).

If it says the SHA-1 does not match, the ISO is not the dump the patch was made for
(or is already patched).
