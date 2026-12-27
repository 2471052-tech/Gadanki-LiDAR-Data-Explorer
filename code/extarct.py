import struct
import sys
from pathlib import Path

HEADER_SIZE = 256
DWELL_UNIT_NAMES = {0: "us", 1: "ms", 2: "sec", 3: "ns"}
DWELL_TO_US = {
    0: 1.0,          # us -> us
    1: 1_000.0,      # ms -> us
    2: 1_000_000.0,  # sec -> us
    3: 0.001,        # ns -> us
}

def read_cstr(buf: bytes) -> str:
    return buf.split(b"\x00", 1)[0].decode(errors="replace")

def parse_header(header: bytes) -> dict:
    if len(header) < HEADER_SIZE:
        raise ValueError(f"Header too short: got {len(header)} bytes, need {HEADER_SIZE}")
    h = {}
    h["must_be_neg4"] = struct.unpack_from("<h", header, 0)[0]
    h["trigger_mode"] = header[2]
    h["dwell_mode"] = header[3]
    h["dwell_units_code"] = header[4]
    h["dwell_units"] = DWELL_UNIT_NAMES.get(header[4], "unknown")
    h["acq_mode"] = header[5]
    h["dwell_913_us"] = struct.unpack_from("<I", header, 6)[0]
    h["pass_length"] = struct.unpack_from("<H", header, 10)[0]
    h["pass_count"] = struct.unpack_from("<I", header, 12)[0]
    h["pass_count_preset"] = struct.unpack_from("<I", header, 16)[0]
    h["start_time"] = read_cstr(header[20:28])
    h["start_date"] = read_cstr(header[28:36])
    h["marker_channel"] = struct.unpack_from("<H", header, 36)[0]
    h["mcs_number"] = header[38]
    h["calib_type"] = header[39]
    h["calib_units"] = read_cstr(header[40:44])
    h["calib_coeff0"] = struct.unpack_from("<f", header, 44)[0]
    h["calib_coeff1"] = struct.unpack_from("<f", header, 48)[0]
    h["ext_dwell_threshold_v"] = struct.unpack_from("<f", header, 52)[0]
    h["replace_then_sum_supported"] = header[61]
    h["id_byte"] = header[62]
    h["programmable_dwell_threshold_v"] = header[63]
    det_len = header[64]
    h["detector_description"] = header[65:65 + det_len].decode(errors="replace")
    samp_len = header[128]
    h["sample_description"] = header[129:129 + samp_len].decode(errors="replace")
    h["linear_display_flag"] = header[192]
    h["linear_scale"] = header[193]
    h["display_start_channel"] = struct.unpack_from("<H", header, 194)[0]
    h["display_num_channels"] = struct.unpack_from("<H", header, 196)[0]
    h["discriminator_select"] = header[208]
    h["discriminator_edge"] = header[209]
    h["discriminator_voltage"] = struct.unpack_from("<f", header, 210)[0]
    h["sca_upper_v"] = struct.unpack_from("<f", header, 214)[0]
    h["sca_lower_v"] = struct.unpack_from("<f", header, 218)[0]
    h["dwell_time"] = struct.unpack_from("<f", header, 222)[0]
    h["settings_consistent"] = header[226]
    h["calib_coeff2"] = struct.unpack_from("<f", header, 240)[0]
    h["calib_coeff3"] = struct.unpack_from("<f", header, 244)[0]
    h["mcs_id"] = read_cstr(header[248:256])
    return h

def load_spectrum(path: Path):
    data = path.read_bytes()
    if len(data) < HEADER_SIZE:
        raise ValueError("File is smaller than the 256-byte header, not a valid .MCS file")
    header_bytes = data[:HEADER_SIZE]
    body = data[HEADER_SIZE:]
    h = parse_header(header_bytes)
    pass_length = h["pass_length"]
    n_ints_available = len(body) // 4
    if n_ints_available < pass_length:
        raise ValueError(
            f"File only contains {n_ints_available} data values, "
            f"but header says Pass Length = {pass_length}"
        )
    counts = struct.unpack_from(f"<{pass_length}I", body, 0)
    return h, counts

def dwell_time_us(h: dict) -> float:
    factor = DWELL_TO_US.get(h["dwell_units_code"])
    if factor is None:
        raise ValueError(f"Unknown dwell units code: {h['dwell_units_code']}")
    return h["dwell_time"] * factor

def write_asc(out_path:Path , h: dict, counts, time_decimals: int = 4):
    dwell_us = dwell_time_us(h)
    lines = []
    for i, c in enumerate(counts):
        t = i * dwell_us
        lines.append(f"{t:.{time_decimals}f} {c}")
    out_path.write_text("\r\n".join(lines) + "\r\n", newline="")

def write_excel_friendly(out_path: Path, h: dict, counts, time_decimals: int = 4):
    dwell_us = dwell_time_us(h)
    lines = ["Time\tCounts"]
    for i, c in enumerate(counts):
        t = i * dwell_us
        lines.append(f"{t:.{time_decimals}f}\t{c}")
    out_path.write_text("\n".join(lines) + "\n")

def main():
    # Your file path is set here:
    in_path = Path(r"C:\Users\Hp\Desktop\gadanki\20050106\p130.932")

    if not in_path.exists():
        print(f"ERROR: file not found: {in_path}", file=sys.stderr)
        sys.exit(1)

    h, counts = load_spectrum(in_path)
    print("Decoded header:")
    for k, v in h.items():
        print(f"  {k}: {v}")
    print(f" -> {len(counts)} channels decoded, dwell = {dwell_time_us(h):.4f} us/channel")

    # Saves to: C:\Users\Hp\Downloads\data\20050106\Copy of p130.001.Asc
    out_path = in_path.with_suffix(".Asc")
    write_asc(out_path, h, counts)
    print(f"\nWrote {len(counts)} lines to: {out_path}")

    # Also saves an Excel-friendly version: Copy of p130.001.txt
    excel_path = out_path.with_suffix(".txt")
    write_excel_friendly(excel_path, h, counts)
    print(f"Also wrote Excel-friendly file to: {excel_path}")

if __name__ == "__main__":
    main()
