//! A test driver for `sha3`, in the Rust dialect: nothing here is proved.
//!
//! Each line of input is `MODE FUNCTION CHUNKS [OUTPUT]`:
//! - MODE is how the message is hashed:
//!   - `once`: the one-shot function (one chunk, and for SHAKE one output size);
//!   - `stream`: a new `KeccakState`, one `append` per chunk, one `extract` per output size;
//!   - `after-wipe`, `after-squeeze`, `after-reset`: as `stream`, but on a state that has
//!     already absorbed a 150-byte message and then extracted 13 bytes with `wipe` set,
//!     extracted 13 bytes without it, or been `reset`. The result must equal a fresh hash.
//! - FUNCTION is sha3_224, sha3_256, sha3_384, sha3_512, shake128 or shake256;
//! - CHUNKS is the message in hex, split by `:` into the pieces given to separate `append`
//!   calls (`-` is the empty message, in one piece);
//! - OUTPUT, for SHAKE only, is the sizes of successive `extract` calls, split by `,`.
//!
//! It prints the output in hex, one line per request. Malformed input stops it with a panic.

use sha3::KeccakState;
use std::io::BufRead;

fn hex_value(c: u8) -> u8 {
    match c {
        b'0'..=b'9' => c - b'0',
        b'a'..=b'f' => c - b'a' + 10,
        b'A'..=b'F' => c - b'A' + 10,
        _ => panic!("not hex"),
    }
}

fn unhex(text: &[u8]) -> Vec<u8> {
    if text.len() % 2 != 0 {
        panic!("odd number of hex digits");
    }
    let mut out = Vec::new();
    let mut i = 0;
    while i + 1 < text.len() {
        out.push(hex_value(text[i]) * 16 + hex_value(text[i + 1]));
        i += 2;
    }
    out
}

fn hex(bytes: &[u8]) -> String {
    let digits = b"0123456789abcdef";
    let mut out = String::new();
    for &b in bytes {
        out.push(digits[(b >> 4) as usize] as char);
        out.push(digits[(b & 15) as usize] as char);
    }
    out
}

fn split(text: &[u8], sep: u8) -> Vec<Vec<u8>> {
    let mut parts = Vec::new();
    let mut part = Vec::new();
    for &c in text {
        if c == sep {
            parts.push(part);
            part = Vec::new();
        } else {
            part.push(c);
        }
    }
    parts.push(part);
    parts
}

fn number(text: &[u8]) -> usize {
    if text.is_empty() {
        panic!("empty number");
    }
    let mut n: usize = 0;
    for &c in text {
        if c < b'0' || c > b'9' {
            panic!("not a number");
        }
        n = n * 10 + (c - b'0') as usize;
    }
    n
}

fn one_shot(function: &[u8], data: &[u8], sizes: &[usize]) -> Vec<u8> {
    if function == b"sha3_224" {
        let mut out = [0u8; 28];
        sha3::sha3_224(data, &mut out);
        return out.to_vec();
    }
    if function == b"sha3_256" {
        let mut out = [0u8; 32];
        sha3::sha3_256(data, &mut out);
        return out.to_vec();
    }
    if function == b"sha3_384" {
        let mut out = [0u8; 48];
        sha3::sha3_384(data, &mut out);
        return out.to_vec();
    }
    if function == b"sha3_512" {
        let mut out = [0u8; 64];
        sha3::sha3_512(data, &mut out);
        return out.to_vec();
    }
    if sizes.len() != 1 {
        panic!("one-shot SHAKE needs one output size");
    }
    let mut out = vec![0u8; sizes[0]];
    if function == b"shake128" {
        sha3::shake128(data, &mut out);
    } else if function == b"shake256" {
        sha3::shake256(data, &mut out);
    } else {
        panic!("unknown function");
    }
    out
}

fn run(mode: &[u8], function: &[u8], chunks: &[Vec<u8>], sizes: &[usize]) -> Vec<u8> {
    if mode == b"once" {
        if chunks.len() != 1 {
            panic!("one-shot needs one chunk");
        }
        return one_shot(function, &chunks[0], sizes);
    }

    let (mut state, digest) = if function == b"sha3_224" {
        (KeccakState::sha3_224(), 28)
    } else if function == b"sha3_256" {
        (KeccakState::sha3_256(), 32)
    } else if function == b"sha3_384" {
        (KeccakState::sha3_384(), 48)
    } else if function == b"sha3_512" {
        (KeccakState::sha3_512(), 64)
    } else if function == b"shake128" {
        (KeccakState::shake128(), 0)
    } else if function == b"shake256" {
        (KeccakState::shake256(), 0)
    } else {
        panic!("unknown function")
    };

    if mode != b"stream" {
        let mut junk = Vec::new();
        for i in 0..150usize {
            junk.push((i * 7 + 3) as u8);
        }
        state.append(&junk);
        let mut out = [0u8; 13];
        if mode == b"after-wipe" {
            state.extract(&mut out, true);
        } else if mode == b"after-squeeze" {
            state.extract(&mut out, false);
        } else if mode == b"after-reset" {
            state.reset();
        } else {
            panic!("unknown mode");
        }
    }

    for chunk in chunks {
        state.append(chunk);
    }
    let mut all = Vec::new();
    if digest > 0 {
        if !sizes.is_empty() {
            panic!("SHA-3 takes no output sizes");
        }
        let mut out = vec![0u8; digest];
        state.extract(&mut out, true);
        all.extend_from_slice(&out);
    } else {
        for &size in sizes {
            let mut out = vec![0u8; size];
            state.extract(&mut out, false);
            all.extend_from_slice(&out);
        }
    }
    all
}

fn main() {
    let stdin = std::io::stdin();
    let mut line = String::new();
    loop {
        line.clear();
        let n = stdin.read_line(&mut line).unwrap();
        if n == 0 {
            break;
        }
        let text = line.as_bytes();
        let text = if text.last() == Some(&b'\n') { &text[..text.len() - 1] } else { text };
        if text.is_empty() {
            continue;
        }
        let fields = split(text, b' ');
        if fields.len() != 3 && fields.len() != 4 {
            panic!("expected MODE FUNCTION CHUNKS [OUTPUT]");
        }
        let chunks: Vec<Vec<u8>> = if fields[2] == b"-" {
            vec![Vec::new()]
        } else {
            split(&fields[2], b':').iter().map(|c| unhex(c)).collect()
        };
        let sizes: Vec<usize> = if fields.len() == 4 {
            split(&fields[3], b',').iter().map(|s| number(s)).collect()
        } else {
            Vec::new()
        };
        println!("{}", hex(&run(&fields[0], &fields[1], &chunks, &sizes)));
    }
}
