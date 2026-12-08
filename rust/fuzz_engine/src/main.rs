use libafl::inputs::{BytesInput, HasTargetBytes};

const FIXTURE: &[u8] = include_bytes!("../../../corpus/tinycc/expressions.c");

fn target_bytes(source: &[u8]) -> Vec<u8> {
    let input = BytesInput::from(source);
    input.target_bytes().to_vec()
}

fn main() {
    let bytes = target_bytes(FIXTURE);
    assert_eq!(bytes, FIXTURE);
    println!(
        "LibAFL BytesInput preserved {} C fixture bytes",
        bytes.len()
    );
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn preserves_fixture_and_arbitrary_bytes() {
        assert_eq!(target_bytes(FIXTURE), FIXTURE);
        assert_eq!(target_bytes(b"\x00\xff"), b"\x00\xff");
        assert!(target_bytes(b"").is_empty());
    }
}
