import sys
from PIL import Image, ImageDraw, ImageFont

# Create test court order with phone number
width, height = 800, 1000
img = Image.new('RGB', (width, height), color='white')
draw = ImageDraw.Draw(img)

# Try to use a better font, fall back to default if not available
try:
    title_font = ImageFont.truetype("arial.ttf", 28)
    header_font = ImageFont.truetype("arial.ttf", 20)
    body_font = ImageFont.truetype("arial.ttf", 16)
except:
    title_font = ImageFont.load_default()
    header_font = ImageFont.load_default()
    body_font = ImageFont.load_default()

# Court header
y = 30
draw.text((width//2 - 200, y), "IN THE COURT OF ADDITIONAL DISTRICT JUDGE", fill='black', font=title_font)
y += 40
draw.text((width//2 - 150, y), "Bangalore Urban District", fill='black', font=header_font)

# Case details
y += 60
draw.text((50, y), "CASE NUMBER: KATK61-000846-2023", fill='black', font=body_font)
y += 30
draw.text((50, y), "CASE TITLE: Annapurna vs Chowda Shetty D.C.", fill='black', font=body_font)

# Petitioner details with phone
y += 50
draw.text((50, y), "PETITIONER:", fill='black', font=header_font)
y += 30
draw.text((50, y), "Name: Annapurna", fill='black', font=body_font)
y += 25
draw.text((50, y), "Phone: +91-9036165603", fill='black', font=body_font)
y += 25
draw.text((50, y), "Email: annapurna@example.com", fill='black', font=body_font)

# Respondent
y += 50
draw.text((50, y), "RESPONDENT: Chowda Shetty D.C.", fill='black', font=body_font)

# Court name
y += 50
draw.text((50, y), "COURT:", fill='black', font=header_font)
y += 30
draw.text((50, y), "The Court of Prameelam, Addl Sr Civil Judge and JMFC,", fill='black', font=body_font)
y += 25
draw.text((50, y), "MADHUGIRI, TUMKUR", fill='black', font=body_font)

# Order details
y += 60
draw.text((50, y), "ORDER", fill='black', font=title_font)
y += 40
draw.text((50, y), "ORDER DATE: 2023-09-06", fill='black', font=body_font)

y += 40
order_text = """The respondent is summoned to appear in court on 10-11-2023 
at 11:00 o'clock in the forenoon, and produce all documents 
upon which they intend to rely in support of their defence. 

In default of appearance, the suit will be heard and 
determined in their absence.

DEADLINES:
1. HEARING DATE: 10th November 2023 at 11:00 AM
2. FILE REPLY: 1st November 2023 (Last date)
3. DOCUMENT SUBMISSION: 25th October 2023"""

for line in order_text.split('\n'):
    draw.text((50, y), line, fill='black', font=body_font)
    y += 25

# Footer
y += 60
draw.text((50, y), "Court Seal", fill='black', font=header_font)
y += 30
draw.text((50, y), "Date: 06/09/2023", fill='black', font=body_font)
y += 30
draw.text((50, y), "For further information, contact: 080-12345678", fill='black', font=body_font)

# Save
output_path = "test_court_order_with_phone.jpg"
img.save(output_path, quality=95)
print(f"✓ Created test court order: {output_path}")
print(f"✓ Contains phone: 9036165603")
print(f"✓ Contains 3 deadlines:")
print(f"  - Hearing: 2023-11-10")
print(f"  - File Reply: 2023-11-01")
print(f"  - Document Submission: 2023-10-25")
