#!/usr/bin/env python3
"""
Barcode Web UI (Streamlit)
Run with: streamlit run barcode_web_ui.py
"""

import os
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
import io

# ==================== CORE LOGIC (from dashboard) ====================

def upc_ean_check_digit(base_str):
    s = 0
    for i, d in enumerate(reversed(base_str)):
        digit = int(d)
        s += digit * (3 if i % 2 == 0 else 1)
    return (10 - (s % 10)) % 10

def normalize_and_validate(code, code_type):
    """Returns (is_valid, message, normalized_code)"""
    code = code.strip()
    if not code.isdigit() and code_type != "Code128":
        return False, "Code must be numeric for this type", code

    if code_type == "UPC-A":
        if len(code) == 11:
            check = upc_ean_check_digit(code)
            new_code = code + str(check)
            return True, f"Auto-completed check digit → {new_code}", new_code
        if len(code) != 12:
            return False, "UPC-A requires 11 or 12 digits", code
        base = code[:-1]
        expected = upc_ean_check_digit(base)
        return int(code[-1]) == expected, f"Check digit {'valid' if int(code[-1]) == expected else 'INVALID'}", code

    elif code_type == "EAN-13":
        # Accept 11 or 12 digits as base (pad 11-digit with leading 0)
        if len(code) == 11:
            code = "0" + code
        if len(code) == 12:
            check = upc_ean_check_digit(code)
            new_code = code + str(check)
            return True, f"Auto-completed check digit → {new_code}", new_code
        if len(code) != 13:
            return False, "EAN-13 requires 11, 12 or 13 digits", code
        base = code[:-1]
        expected = upc_ean_check_digit(base)
        return int(code[-1]) == expected, f"Check digit {'valid' if int(code[-1]) == expected else 'INVALID'}", code

    elif code_type == "EAN-8":
        if len(code) == 7:
            check = upc_ean_check_digit(code)
            new_code = code + str(check)
            return True, f"Auto-completed check digit → {new_code}", new_code
        if len(code) != 8:
            return False, "EAN-8 requires 7 or 8 digits", code
        base = code[:-1]
        expected = upc_ean_check_digit(base)
        return int(code[-1]) == expected, f"Check digit {'valid' if int(code[-1]) == expected else 'INVALID'}", code

    elif code_type == "UPC-E":
        if len(code) != 8:
            return False, "UPC-E must be exactly 8 digits", code
        return True, "UPC-E format accepted", code

    elif code_type == "Code128":
        if len(code) < 1:
            return False, "Code128 code is empty", code
        return True, "Code128 accepted", code

    return False, "Unknown type", code

def upc_e_to_upc_a(upce):
    if len(upce) != 8 or not upce.isdigit():
        return None
    ns = upce[0]
    d = list(upce[1:7])
    c = upce[7]
    d6 = int(d[5])
    if d6 in (0, 1, 2):
        return ns + d[0] + d[1] + str(d6) + "0000" + d[2] + d[3] + d[4] + c
    elif d6 == 3:
        return ns + d[0] + d[1] + d[2] + "00000" + d[3] + d[4] + c
    elif d6 == 4:
        return ns + d[0] + d[1] + d[2] + d[3] + "00000" + d[4] + c
    else:
        return ns + d[0] + d[1] + d[2] + d[3] + d[4] + "0000" + str(d6) + c

def convert_code(code, from_type, to_type):
    if from_type == to_type:
        return code, None

    # Always allow conversion TO Code128
    if to_type == "Code128":
        return code, None

    # From Code128 to numeric types: only if content looks like a valid base
    if from_type == "Code128":
        if code.isdigit():
            # Let the target normalizer handle check digit auto-completion
            is_valid, msg, normalized = normalize_and_validate(code, to_type)
            if is_valid:
                return normalized, None
            else:
                return None, f"Code128 content is numeric but not valid for {to_type}: {msg}"
        else:
            return None, f"Cannot convert non-numeric Code128 to {to_type}"

    # Existing specific conversions
    if from_type == "UPC-E" and to_type == "UPC-A":
        result = upc_e_to_upc_a(code)
        return (result, None) if result else (None, "Could not convert UPC-E to UPC-A")

    if from_type == "UPC-A" and to_type == "UPC-E":
        return None, "UPC-A to UPC-E compression not fully implemented yet"

    # UPC-A to EAN-13: Prepend '0' and recalculate the EAN-13 check digit
    if from_type == "UPC-A" and to_type == "EAN-13":
        if len(code) != 12 or not code.isdigit():
            return None, "UPC-A must be 12 digits for conversion to EAN-13"
        candidate = "0" + code          # Make 13-digit candidate
        # Force recalculation of correct EAN-13 check digit
        base12 = candidate[:-1]         # First 12 digits
        correct_check = upc_ean_check_digit(base12)
        new_ean13 = base12 + str(correct_check)
        return new_ean13, None

    return None, f"Conversion {from_type} → {to_type} not supported yet"


# ==================== CODE128 GENERATOR ====================

CODE128_PATTERNS = [
    '11011001100', '11001101100', '11001100110', '10010011000', '10010001100',
    '10001001100', '10011001000', '10011000100', '10001100100', '11001001000',
    '11001000100', '11000100100', '10110011100', '10011011100', '10011001110',
    '10111001100', '10011101100', '10011100110', '11001110010', '11001011100',
    '11001001110', '11011100100', '11001110100', '11101101110', '11101001100',
    '11100101100', '11100100110', '11101100100', '11100110100', '11100110010',
    '11011011000', '11011000110', '11000110110', '10100011000', '10001011000',
    '10001000110', '10110001000', '10001101000', '10001100010', '11010001000',
    '11000101000', '11000100010', '10110111000', '10110001110', '10001101110',
    '10111011000', '10111000110', '10001110110', '11101110110', '11010001110',
    '11000101110', '11011101000', '11011100010', '11011101110', '11101011000',
    '11101000110', '11100010110', '11101101000', '11101100010', '11100011010',
    '11101111010', '11001000010', '11110001010', '10100110000', '10100001100',
    '10010110000', '10010000110', '10000101100', '10000100110', '10110010000',
    '10110000100', '10011010000', '10011000010', '10000110100', '10000110010',
    '11000010010', '11001010000', '11110111010', '11000010100', '10001111010',
    '10100111100', '10010111100', '10010011110', '10111100100', '10011110100',
    '10011110010', '11110100100', '11110010100', '11110010010', '11011011110',
    '11011110110', '11110110110', '10101111000', '10100011110', '10001011110',
    '10111101000', '10111100010', '11110101000', '11110100010', '10111011110',
    '10111101110', '11101011110', '11110101110', '11010000100', '11010010000',
    '11010011100', '11000111010'
]

def generate_code128_barcode(data):
    """Generate Code128 barcode image (Code B primarily)."""
    try:
        if not data:
            return None

        # Use Code B start
        symbols = [104]  # Start B

        for char in data:
            val = ord(char)
            if 32 <= val <= 126:  # Printable ASCII for Code B
                symbols.append(val - 32)
            else:
                return None  # Unsupported character

        # Checksum
        checksum = symbols[0]
        for i, val in enumerate(symbols[1:], 1):
            checksum += i * val
        checksum %= 103
        symbols.append(checksum)

        # Stop
        symbols.append(106)

        # Build binary
        binary = ''
        for s in symbols:
            if s < len(CODE128_PATTERNS):
                binary += CODE128_PATTERNS[s]
            else:
                return None

        # Draw
        mw, h, q = 2, 100, 30
        w = q * 2 + len(binary) * mw
        img = Image.new('RGB', (w, h + 50), 'white')
        draw = ImageDraw.Draw(img)

        x = q
        for bit in binary:
            if bit == '1':
                draw.rectangle([x, 10, x + mw - 1, h], fill='black')
            x += mw

        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
        except:
            font = ImageFont.load_default()

        draw.text((q, h + 15), data, fill='black', font=font)
        return img

    except Exception:
        return None


def generate_barcode_image(code, code_type):
    """Returns PIL Image or None. Proper EAN-13 support included."""
    if code_type == "Code128":
        return generate_code128_barcode(code)

    try:
        L = {0:'0001101',1:'0011001',2:'0010011',3:'0111101',4:'0100011',
             5:'0110001',6:'0101111',7:'0111011',8:'0110111',9:'0001011'}
        G = {0:'0100111',1:'0110011',2:'0011011',3:'0100001',4:'0011101',
             5:'0111001',6:'0000101',7:'0010001',8:'0001001',9:'0010111'}
        R = {0:'1110010',1:'1100110',2:'1101100',3:'1000010',4:'1011100',
             5:'1001110',6:'1010000',7:'1000100',8:'1001000',9:'1110100'}

        # EAN-13 parity map for first digit (L or G patterns for digits 2-7)
        PARITY = {
            0: 'LLLLLL', 1: 'LLGLGG', 2: 'LLGGLG', 3: 'LLGGGL',
            4: 'LGLLGG', 5: 'LGGLLG', 6: 'LGGLGL', 7: 'LGLGLG',
            8: 'LGLGGL', 9: 'LGGLGL'
        }

        digits = [int(d) for d in str(code) if d.isdigit()]

        # Use proper EAN-13 encoding for any 13-digit code (more robust)
        if len(digits) == 13:
            d1 = digits[0]
            left_digits = digits[1:7]
            right_digits = digits[7:13]
            parity = PARITY.get(d1, 'LLLLLL')

            binary = '101'
            for i, d in enumerate(left_digits):
                binary += L[d] if parity[i] == 'L' else G[d]
            binary += '01010'
            for d in right_digits:
                binary += R[d]
            binary += '101'
        else:
            # Fallback for UPC-A and shorter codes
            if len(digits) < 12:
                return None
            binary = '101' + ''.join(L[d] for d in digits[:6]) + '01010' + ''.join(R[d] for d in digits[6:12]) + '101'

        mw, h, q = 2, 120, 30
        w = q*2 + len(binary) * mw
        img = Image.new('RGB', (w, h + 60), 'white')
        draw = ImageDraw.Draw(img)

        x = q
        for bit in binary:
            if bit == '1':
                draw.rectangle([x, 15, x + mw - 1, h], fill='black')
            x += mw

        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
        except:
            font = ImageFont.load_default()

        # Format text nicely for EAN-13
        if len(digits) == 13:
            display_text = f"{digits[0]} {''.join(map(str, digits[1:7]))} {''.join(map(str, digits[7:13]))}"
        else:
            display_text = str(code)

        draw.text((q, h + 20), display_text, fill='black', font=font)
        return img
    except Exception as e:
        st.error(f"Image generation error: {e}")
        return None

# ==================== STREAMLIT UI ====================

st.set_page_config(page_title="Barcode Dashboard", page_icon="📊", layout="centered")
st.title("📊 Barcode Dashboard")
st.caption("Validate • Auto-complete check digits • Generate barcodes • Convert types")

with st.sidebar:
    st.header("Instructions")
    st.markdown("""
    1. Enter your item code
    2. Select the **input type**
    3. Click **Validate**
    4. Choose to **Generate Barcode** or **Convert**
    """)
    st.info("Supports auto-completion of missing check digits for UPC-A, EAN-13, and EAN-8.")

# Main input
col1, col2 = st.columns([3, 2])
with col1:
    item_code = st.text_input("Item Code", placeholder="e.g. 40016398949 or 03684736", key="item_code")
with col2:
    input_type = st.selectbox(
        "Input Type",
        ["UPC-A", "UPC-E", "EAN-13", "EAN-8", "Code128"],
        index=0
    )

if st.button("🔍 Validate & Auto-complete", type="primary", use_container_width=True):
    if not item_code:
        st.warning("Please enter an item code.")
    else:
        is_valid, msg, normalized = normalize_and_validate(item_code, input_type)
        st.session_state["normalized_code"] = normalized
        st.session_state["input_type"] = input_type

        if is_valid:
            st.success(f"✅ {msg}")
            if normalized != item_code:
                st.info(f"Using completed code: **{normalized}**")
        else:
            st.error(f"❌ {msg}")

# Show current working code
if "normalized_code" in st.session_state:
    current_code = st.session_state["normalized_code"]
    current_type = st.session_state.get("input_type", input_type)

    st.divider()
    st.subheader(f"Current Code: `{current_code}` ({current_type})")

    tab1, tab2 = st.tabs(["📷 Generate Barcode", "🔄 Convert Type"])

    with tab1:
        if st.button("Generate Barcode Image", use_container_width=True):
            img = generate_barcode_image(current_code, current_type)
            if img:
                st.image(img, caption=f"{current_type}: {current_code}", width="stretch")
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                st.download_button(
                    label="⬇️ Download PNG",
                    data=buf.getvalue(),
                    file_name=f"barcode_{current_code}.png",
                    mime="image/png"
                )
            else:
                if current_type == "Code128":
                    st.info("Image generation for Code128 is not supported yet in this UI.")
                else:
                    st.warning("Could not generate barcode image for this type/code.")

    with tab2:
        target_type = st.selectbox(
            "Convert to",
            [t for t in ["UPC-A", "UPC-E", "EAN-13", "EAN-8", "Code128"] if t != current_type],
            key="target"
        )

        if st.button("Convert", use_container_width=True):
            converted, err = convert_code(current_code, current_type, target_type)
            if err:
                st.error(err)
            else:
                st.success(f"Converted to **{target_type}**: `{converted}`")
                # Always re-validate / auto-complete check digit on the target
                is_valid2, msg2, norm2 = normalize_and_validate(converted, target_type)
                if is_valid2:
                    if norm2 != converted:
                        st.info(f"Auto-completed on target: **{norm2}**")
                    else:
                        st.info(msg2)
                    if st.button(f"Generate {target_type} Barcode", key="gen_converted"):
                        img2 = generate_barcode_image(norm2, target_type)
                        if img2:
                            st.image(img2, caption=f"{target_type}: {norm2}", width="stretch")
                            buf2 = io.BytesIO()
                            img2.save(buf2, format="PNG")
                            st.download_button("⬇️ Download Converted Barcode", buf2.getvalue(), 
                                               file_name=f"barcode_{norm2}.png", mime="image/png")
                        else:
                            if target_type == "Code128":
                                st.info("Image generation for Code128 is not supported yet.")
                            else:
                                st.warning("Could not generate barcode image for the converted code.")

st.divider()
st.caption("Built on top of the Barcode Dashboard logic • Auto check-digit completion enabled")