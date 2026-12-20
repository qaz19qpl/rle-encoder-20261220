# Fastest Run-Length Encoder

[![make.fun bounty](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58.svg)](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)
[![rank](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/qaz19qpl/rle-encoder-20261220/rank.svg)](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)
[![reward](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/qaz19qpl/rle-encoder-20261220/reward.svg)](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)

Entry for the [make.fun](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)
"Fastest Run-Length Encoder" bounty: encode one line of lowercase letters by
run length (`aaabbc` -> `a3b2c1`) as fast as possible in Python 3.13,
standard library only.

`main.py` reads the single `<id>.in` file from the input directory
(`MAKEFUN_INPUT_DIR`, falling back to `/input`) and writes the encoding to
`<id>.out` in the output directory (`MAKEFUN_OUTPUT_DIR`, falling back to
`/output`).

## Method

Almost every step is a C-level bytes/big-int operation instead of a
per-letter Python loop:

1. XOR the line, as one big integer, with itself shifted by one byte.
   Byte *i* is `s[i] ^ s[i-1]`, zero exactly when a letter continues the
   previous run. Mapping nonzero to 1 gives a boundary mask.
2. Splitting the mask on `b"\x01"` yields one zero-chunk per run whose
   length is run length − 1, so `bytes(map(len, chunks))` is every run
   length, computed in C.
3. Run letters are the input bytes at boundary positions, selected by
   expanding the mask to `0xFF`/`0x00` bytes with big-int arithmetic,
   AND-ing with the input, and deleting zero bytes via `bytes.translate`.
4. Letters and count digits are interleaved with strided slice
   assignment. Runs of length 1–9 get their digit from a translate table;
   longer runs get a placeholder patched afterwards via `bytes.find`
   scans (runs over 255 letters take an `array('I')` length fallback).

No `re` or `itertools` import: on the grading machine those imports alone
cost more than the whole encoding of a short line.

## License

MIT — see [LICENSE](LICENSE).
