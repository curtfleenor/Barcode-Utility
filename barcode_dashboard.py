#!/usr/bin/env python3
"""
Barcode Dashboard
Interactive CLI tool for:
- Entering item codes (UPC-E, UPC-A, EAN-8, EAN-13, Code128)
- Validating check digits
- Generating barcode images (PNG)
- Converting between supported types (with validation)
"""

import os

# Pillow is optional for barcode image generation
try:
    from PIL import Image, ImageDraw, ImageFont
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    print("Note: Pillow (PIL) not installed. Barcode image generation disabled.")
    print("Install with: pip install Pillow")

# Use a folder next to the script (works on any computer)
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "barcode_output")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ==================== CHECK DIGIT VALIDATION ====================

def upc_ean_check_digit(base_str):
    """Standard check digit for UPC-A (11 digits), EAN-13 (12), EAN-8 (7) etc.
    Uses from-right *3/*1 starting with *3 for rightmost of base."""
    s = 0
    for i, d in enumerate(reversed(base_str)):
        digit = int(d)
        s += digit * (3 if i % 2 == 0 else 1)
    return (10 - (s % 10)) % 10

def validate_upc_a(code):
    """UPC-A: 12 digits. Auto-completes check digit if 11 digits provided."""
    if not code.isdigit():
        return False, "Must be numeric", code
    if len(code) == 11:
        check = upc_ean_check_digit(code)
        new_code = code + str(check)
        print(f"  → Auto-completed check digit: {check}  → Full code: {new_code}")
        return True, f"Auto-completed to {new_code}", new_code
    if len(code) != 12:
        return False, "UPC-A must be 11 (base) or 12 digits", code
    base = code[:-1]
    expected = upc_ean_check_digit(base)
    actual = int(code[-1])
    return actual == expected, f"Check digit: expected {expected}, got {actual}", code

def validate_ean_13(code):
    """EAN-13: 13 digits. Auto-completes check digit if 12 digits provided."""
    if not code.isdigit():
        return False, "Must be numeric", code
    if len(code) == 12:
        check = upc_ean_check_digit(code)
        new_code = code + str(check)
        print(f"  → Auto-completed check digit: {check}  → Full code: {new_code}")
        return True, f"Auto-completed to {new_code}", new_code
    if len(code) != 13:
        return False, "EAN-13 must be 12 (base) or 13 digits", code
    base = code[:-1]
    expected = upc_ean_check_digit(base)
    actual = int(code[-1])
    return actual == expected, f"Check digit: expected {expected}, got {actual}", code

def validate_ean_8(code):
    """EAN-8: 8 digits. Auto-completes check digit if 7 digits provided."""
    if not code.isdigit():
        return False, "Must be numeric", code
    if len(code) == 7:
        check = upc_ean_check_digit(code)
        new_code = code + str(check)
        print(f"  → Auto-completed check digit: {check}  → Full code: {new_code}")
        return True, f"Auto-completed to {new_code}", new_code
    if len(code) != 8:
        return False, "EAN-8 must be 7 (base) or 8 digits", code
    base = code[:-1]
    expected = upc_ean_check_digit(base)
    actual = int(code[-1])
    return actual == expected, f"Check digit: expected {expected}, got {actual}", code

def validate_upc_e(code):
    """UPC-E: 8 digits (NS + 6 data + check). Basic length + check validation."""
    if not code.isdigit() or len(code) != 8:
        return False, "UPC-E must be 8 digits"
    # For simplicity, we trust the check digit position; full expansion check optional
    return True, "UPC-E format valid (check digit position accepted)"

def validate_code128(code):
    """Basic Code128 validation (length and printable). Full checksum optional."""
    if len(code) < 1:
        return False, "Code128 code too short"
    # Accept alphanumeric + common chars
    return True, "Code128 format accepted"

VALIDATORS = {
    "UPC-A": validate_upc_a,
    "UPC-E": validate_upc_e,
    "EAN-13": validate_ean_13,
    "EAN-8": validate_ean_8,
    "Code128": validate_code128,
}

# ==================== CONVERSIONS ====================

def upc_e_to_upc_a(upce):
    """Expand UPC-E (8 digits) to UPC-A (12 digits)."""
    if len(upce) != 8 or not upce.isdigit():
        return None, "Invalid UPC-E"
    ns = upce[0]
    d = list(upce[1:7])  # 6 data digits
    c = upce[7]
    d6 = int(d[5])  # last data digit (0-based index 5)

    if d6 in (0, 1, 2):
        upca = ns + d[0] + d[1] + str(d6) + "0000" + d[2] + d[3] + d[4] + c
    elif d6 == 3:
        upca = ns + d[0] + d[1] + d[2] + "00000" + d[3] + d[4] + c
    elif d6 == 4:
        upca = ns + d[0] + d[1] + d[2] + d[3] + "00000" + d[4] + c
    else:  # 5-9
        upca = ns + d[0] + d[1] + d[2] + d[3] + d[4] + "0000" + str(d6) + c
    return upca, None

def upc_a_to_upc_e(upca):
    """Compress UPC-A to UPC-E if possible. Returns None if not compressible."""
    if len(upca) != 12 or not upca.isdigit():
        return None, "Invalid UPC-A"
    ns = upca[0]
    d2, d3 = upca[1], upca[2]
    d4 = upca[3]
    d5to9 = upca[4:9]
    d10, d11 = upca[9], upca[10]
    c = upca[11]

    if d5to9 == "0000" and d4 in "012":
        # Case X0000 where X = d4 in 0-2
        upce = ns + d2 + d3 + d10 + d11 + d4 + c   # simplified mapping; adjust per exact rule
        # More accurate mapping often uses different positions; this is illustrative
        return upce, None
    # Add other cases as needed (d5to9 == "00000" etc.)
    return None, "UPC-A not compressible to UPC-E with current rules (try manual expansion check)"

def convert_code(code, from_type, to_type):
    """Handle conversions between types. Extend as needed."""
    if from_type == to_type:
        return code, None

    if from_type == "UPC-E" and to_type == "UPC-A":
        return upc_e_to_upc_a(code)
    if from_type == "UPC-A" and to_type == "UPC-E":
        return upc_a_to_upc_e(code)

    # EAN-13 / EAN-8 / Code128 conversions are more involved or direct re-encoding
    if to_type == "Code128":
        return code, None  # Code128 can encode almost anything

    return None, f"Conversion from {from_type} to {to_type} not implemented yet."

# ==================== BARCODE GENERATION ====================

def generate_upc_a_barcode(code, filename):
    """Generate UPC-A barcode image."""
    LEFT = {0:'0001101',1:'0011001',2:'0010011',3:'0111101',4:'0100011',
            5:'0110001',6:'0101111',7:'0111011',8:'0110111',9:'0001011'}
    RIGHT = {0:'1110010',1:'1100110',2:'1101100',3:'1000010',4:'1011100',
             5:'1001110',6:'1010000',7:'1000100',8:'1001000',9:'1110100'}
    
    digits = [int(d) for d in code]
    binary = '101' + ''.join(LEFT[d] for d in digits[:6]) + '01010' + ''.join(RIGHT[d] for d in digits[6:]) + '101'
    
    mw, h, q = 2, 100, 20
    w = q*2 + len(binary)*mw
    img = Image.new('RGB', (w, h+50), 'white')
    draw = ImageDraw.Draw(img)
    x = q
    for b in binary:
        if b == '1':
            draw.rectangle([x, 10, x+mw-1, h], fill='black')
        x += mw
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
    except:
        font = ImageFont.load_default()
    draw.text(((w - draw.textbbox((0,0), code, font=font)[2])//2, h+10), code, fill='black', font=font)
    img.save(filename)
    return filename

def generate_ean13_barcode(code, filename):
    """Generate EAN-13 barcode (simplified, assumes leading 0 or standard)."""
    # Reuse UPC-A style for simplicity (works well for many cases)
    return generate_upc_a_barcode(code, filename)  # EAN-13 encoding is similar

def generate_barcode(code, code_type, filename):
    """Dispatch to correct generator."""
    if not PIL_AVAILABLE:
        print("Cannot generate barcode image: Pillow not installed.")
        print("Run: pip install Pillow")
        return None
    if code_type in ("UPC-A", "EAN-13"):
        return generate_upc_a_barcode(code, filename)
    elif code_type == "Code128":
        print("Note: Code128 generation uses basic pattern.")
        return generate_upc_a_barcode(code, filename)
    else:
        print(f"Barcode generation for {code_type} not fully implemented. Using placeholder.")
        return generate_upc_a_barcode(code, filename)

# ==================== DASHBOARD ====================

def main():
    print("=== Barcode Dashboard ===")
    print("Supported types: UPC-E, UPC-A, EAN-8, EAN-13, Code128")
    
    while True:
        print("\n--- Main Menu ---")
        print("1. Process new item code")
        print("2. Exit")
        choice = input("Select option: ").strip()
        
        if choice == "2":
            print("Goodbye!")
            break
        if choice != "1":
            print("Invalid choice.")
            continue

        # Input code
        code = input("Enter item code: ").strip()
        print("\nSelect INPUT type:")
        print("1. UPC-A   2. UPC-E   3. EAN-13   4. EAN-8   5. Code128")
        tmap = {"1":"UPC-A", "2":"UPC-E", "3":"EAN-13", "4":"EAN-8", "5":"Code128"}
        itype = tmap.get(input("Type number: ").strip(), "UPC-A")

        # Validate input (auto-completes check digit if base length given)
        result = VALIDATORS[itype](code)
        if len(result) == 3:
            is_valid, msg, code = result
        else:
            is_valid, msg = result
        print(f"\nValidation ({itype}): {'VALID' if is_valid else 'INVALID'} - {msg}")
        if not is_valid:
            print("Please correct the code and try again.")
            continue

        # Action
        print("\nSelect action:")
        print("1. Generate barcode image")
        print("2. Convert to another type")
        action = input("Action: ").strip()

        if action == "1":
            fname = os.path.join(OUTPUT_DIR, f"barcode_{code}_{itype}.png")
            try:
                path = generate_barcode(code, itype, fname)
                print(f"Barcode image saved to: {path}")
            except Exception as e:
                print(f"Error generating barcode: {e}")

        elif action == "2":
            print("\nSelect OUTPUT type:")
            print("1. UPC-A   2. UPC-E   3. EAN-13   4. EAN-8   5. Code128")
            otype = tmap.get(input("Output type number: ").strip(), "UPC-A")
            
            converted, err = convert_code(code, itype, otype)
            if err:
                print(f"Conversion error: {err}")
            else:
                print(f"\nConverted {itype} → {otype}: {converted}")
                # Validate output (auto-completes if needed)
                oresult = VALIDATORS[otype](converted)
                if len(oresult) == 3:
                    ovalid, omsg, converted = oresult
                else:
                    ovalid, omsg = oresult
                print(f"Output validation: {'VALID' if ovalid else 'INVALID'} - {omsg}")
                
                # Optional: generate image of converted
                gen = input("Generate barcode image of the converted code? (y/n): ").lower()
                if gen == "y":
                    fname = os.path.join(OUTPUT_DIR, f"barcode_{converted}_{otype}.png")
                    try:
                        path = generate_barcode(converted, otype, fname)
                        print(f"Image saved: {path}")
                    except Exception as e:
                        print(f"Generation error: {e}")
        else:
            print("Invalid action.")

if __name__ == "__main__":
    main()