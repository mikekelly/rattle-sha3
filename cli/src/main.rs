//! A test driver for `sha3`, in the Rust dialect: nothing here is proved.
//!
//! Each line of input is `FUNCTION CHUNKS OUTPUT`:
//! - FUNCTION is sha3_224, sha3_256, sha3_384, sha3_512, shake128 or shake256;
//! - CHUNKS is the message in hex, split by `:` into the pieces given to separate `append`
//!   calls (`-` is the empty message);
//! - OUTPUT, for SHAKE, is the sizes of successive `extract` calls, split by `,`; for SHA-3
//!   it is ignored.
//!
//! A message in one piece, with one output, goes through the one-shot functions. Otherwise
//! the driver uses `KeccakState` directly. It prints the output in hex, one line per request.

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
    let mut n = 0;
    for &c in text {
        n = n * 10 + (c - b'0') as usize;
    }
    n
}

fn run(function: &[u8], chunks: &[Vec<u8>], sizes: &[usize]) -> Vec<u8> {
    let one_shot = chunks.len() == 1 && sizes.len() <= 1;
    if function == b"sha3_224" && one_shot {
        let mut out = [0u8; 28];
        sha3::sha3_224(&chunks[0], &mut out);
        return out.to_vec();
    }
    if function == b"sha3_256" && one_shot {
        let mut out = [0u8; 32];
        sha3::sha3_256(&chunks[0], &mut out);
        return out.to_vec();
    }
    if function == b"sha3_384" && one_shot {
        let mut out = [0u8; 48];
        sha3::sha3_384(&chunks[0], &mut out);
        return out.to_vec();
    }
    if function == b"sha3_512" && one_shot {
        let mut out = [0u8; 64];
        sha3::sha3_512(&chunks[0], &mut out);
        return out.to_vec();
    }
    if function == b"shake128" && one_shot {
        let mut out = vec![0u8; sizes[0]];
        sha3::shake128(&chunks[0], &mut out);
        return out;
    }
    if function == b"shake256" && one_shot {
        let mut out = vec![0u8; sizes[0]];
        sha3::shake256(&chunks[0], &mut out);
        return out;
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
    for chunk in chunks {
        state.append(chunk);
    }
    let mut all = Vec::new();
    if digest > 0 {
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
        let chunks: Vec<Vec<u8>> = if fields[1] == b"-" {
            vec![Vec::new()]
        } else {
            split(&fields[1], b':').iter().map(|c| unhex(c)).collect()
        };
        let sizes: Vec<usize> = if fields.len() > 2 {
            split(&fields[2], b',').iter().map(|s| number(s)).collect()
        } else {
            Vec::new()
        };
        println!("{}", hex(&run(&fields[0], &chunks, &sizes)));
    }
}
