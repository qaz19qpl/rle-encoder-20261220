"""Fastest run-length encoder.

Reads the single <id>.in file from the input directory (MAKEFUN_INPUT_DIR,
falling back to /input) holding one line of lowercase letters, and writes its
run-length encoding (aaabbc -> a3b2c1) to <id>.out in the output directory
(MAKEFUN_OUTPUT_DIR, falling back to /output).

Method: almost every step is a C-level bytes/big-int operation instead of a
per-letter Python loop, which is what makes this fast on lines with ~200k
runs:

1. XOR the line (as one big integer) with itself shifted by one byte.  Byte i
   of the result is s[i] ^ s[i-1], which is zero exactly when letter i
   continues the previous run, and byte 0 is s[0] itself (nonzero).  Mapping
   nonzero -> 1 gives a boundary mask: 1 at the first letter of each run,
   0 elsewhere.
2. Splitting the mask on b"\\x01" yields one chunk of zeros per run whose
   length is (run length - 1), so bytes(map(len, chunks)) is every run
   length minus one, computed in C.
3. The run letters are the input bytes at boundary positions: expand the
   mask to 0xFF/0x00 bytes with big-int arithmetic, AND it with the input,
   then delete the zero bytes with bytes.translate.
4. Interleave letters and count digits with strided slice assignment.
   Runs of length 1-9 get their digit directly from a translate table;
   longer runs get a NUL placeholder and are patched afterwards by
   scanning for placeholders with bytes.find (there are few of them in
   most inputs, and even 19k patches beat a per-run Python loop).
   Runs longer than 255 take an array('I') fallback for the lengths.
"""

import os

# Translate table: 0 -> 0, any nonzero byte -> 1.
_NONZERO_TO_ONE = bytes([0] + [1] * 255)
# Translate table for (run length - 1): lengths 1-9 -> '1'-'9', else NUL
# placeholder to be patched with the full decimal count.
_DIGIT_OR_PLACEHOLDER = bytes(48 + v + 1 if v < 9 else 0 for v in range(256))


def encode(s):
    """Return the run-length encoding of bytes s (lowercase letters)."""
    n = len(s)
    if n == 0:
        return b""
    x = int.from_bytes(s, "little")
    # Byte i: s[i] ^ s[i-1] (byte 0 is s[0]); zero iff same letter as before.
    diff = (x ^ (x << 8)).to_bytes(n + 1, "little")[:n]
    mask = diff.translate(_NONZERO_TO_ONE)
    # One zero-chunk per run; chunk length = run length - 1.  The split
    # also produces a leading empty chunk before the first boundary.
    chunks = mask.split(b"\x01")
    del chunks[0]
    runs = len(chunks)
    # Run letters: keep input bytes where the mask is 1, zero the rest,
    # then delete the zeros.  mask bytes are 0/1; (mask << 7) has 0x80 at
    # boundaries, and 0x80 | (0x80 - 1) = 0xFF, with no borrows between
    # bytes because each byte subtracts at most 1 from 0x80 or 0 from 0.
    mask_int = int.from_bytes(mask, "little")
    high = mask_int << 7
    keep = high | (high - mask_int)
    letters = (x & keep).to_bytes(n, "little").translate(None, delete=b"\x00")
    try:
        lengths = bytes(map(len, chunks))  # run length - 1, each <= 255
    except ValueError:
        return _encode_long_runs(letters, chunks, runs)
    digits = lengths.translate(_DIGIT_OR_PLACEHOLDER)
    out = bytearray(2 * runs)
    out[0::2] = letters
    out[1::2] = digits
    if 0 not in digits:
        return bytes(out)
    return _patch_placeholders(out, lambda i: lengths[i] + 1)


def _encode_long_runs(letters, chunks, runs):
    """encode() path for inputs containing a run longer than 256 letters."""
    from array import array

    lengths = array("I", map(len, chunks))  # run length - 1, any size
    raw = bytes(lengths)
    digits = bytearray(raw[0::4].translate(_DIGIT_OR_PLACEHOLDER))
    # A run of 257+ letters can have a low length byte below 9 (e.g. 257
    # letters -> length-1 = 256 -> low byte 0 -> digit '1'); force the
    # placeholder wherever any higher length byte is nonzero.
    # OR the three higher length planes together as big integers (C-level)
    # rather than byte by byte in Python: with many short runs plus one
    # long run this loop over every run dominated the fallback's cost.
    higher_int = 0
    for plane in (raw[1::4], raw[2::4], raw[3::4]):
        higher_int |= int.from_bytes(plane.translate(_NONZERO_TO_ONE), "little")
    if higher_int:
        high = higher_int << 7
        keep = high | (high - higher_int)
        digits = bytearray(
            (int.from_bytes(digits, "little") & ~keep).to_bytes(runs, "little")
        )
    out = bytearray(2 * runs)
    out[0::2] = letters
    out[1::2] = digits
    if 0 not in digits:
        return bytes(out)
    return _patch_placeholders(out, lambda i: lengths[i] + 1)


def _patch_placeholders(out, run_length):
    """Replace each NUL placeholder in out with the run's decimal length.

    out holds letter/placeholder pairs; a placeholder sits at an odd index
    2*i+1 for run i.  Letters are a-z and short counts are '1'-'9', so NUL
    bytes occur only as placeholders.
    """
    pieces = []
    prev = 0
    start = 0
    while True:
        pos = out.find(0, start)
        if pos < 0:
            break
        pieces.append(out[prev:pos])  # everything up to and incl. the letter
        pieces.append(str(run_length(pos // 2)).encode())
        prev = pos + 1
        start = pos + 1
    pieces.append(out[prev:])
    return b"".join(pieces)


def main():
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = None
    for entry in os.listdir(input_dir):
        if entry.endswith(".in"):
            name = entry
            break
        if name is None:
            name = entry
    with open(os.path.join(input_dir, name), "rb") as f:
        data = f.read()
    # Strip whatever line end is present (LF, CRLF, or none).
    line = data.rstrip(b"\r\n")
    result = encode(line)
    os.makedirs(output_dir, exist_ok=True)
    out_name = name[:-3] + ".out" if name.endswith(".in") else name + ".out"
    out_path = os.path.join(output_dir, out_name)
    with open(out_path, "wb") as f:
        f.write(result)
        f.write(b"\n")
    os.chmod(out_path, 0o644)


if __name__ == "__main__":
    main()
