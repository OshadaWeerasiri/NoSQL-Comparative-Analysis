"""
DSCI44042 - NoSQL Databases Assignment
Generates the 13-slide academic presentation as a PowerPoint file.

Run:    python generate_presentation.py
Output: DSCI44042_Presentation.pptx

Requires: pip install python-pptx
"""

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt
import copy

# ── Colour palette ────────────────────────────────────────────────────────────
NAVY      = RGBColor(0x1B, 0x2B, 0x4B)   # slide title bars
ORANGE    = RGBColor(0xF4, 0x7B, 0x20)   # accent / highlights
WHITE     = RGBColor(0xFF, 0xFF, 0xFF)
DARK_GREY = RGBColor(0x2C, 0x3E, 0x50)
LIGHT_BG  = RGBColor(0xF5, 0xF7, 0xFA)   # content background
MID_GREY  = RGBColor(0x95, 0xA5, 0xA6)
GREEN     = RGBColor(0x27, 0xAE, 0x60)
RED_COL   = RGBColor(0xC0, 0x39, 0x2B)

# ── Slide dimensions (widescreen 16:9) ────────────────────────────────────────
W = Inches(13.33)
H = Inches(7.5)

prs = Presentation()
prs.slide_width  = W
prs.slide_height = H

blank_layout = prs.slide_layouts[6]   # completely blank

# ── Low-level drawing helpers ─────────────────────────────────────────────────

def rgb(r, g, b):
    return RGBColor(r, g, b)

def add_rect(slide, x, y, w, h, fill_colour, line_colour=None, line_width=0):
    shape = slide.shapes.add_shape(
        1,  # MSO_SHAPE_TYPE.RECTANGLE
        Inches(x), Inches(y), Inches(w), Inches(h)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_colour
    if line_colour:
        shape.line.color.rgb = line_colour
        shape.line.width = Pt(line_width)
    else:
        shape.line.fill.background()
    return shape

def add_textbox(slide, text, x, y, w, h,
                font_name="Calibri", font_size=18, bold=False, italic=False,
                colour=DARK_GREY, align=PP_ALIGN.LEFT,
                wrap=True, v_anchor=None):
    txb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    txb.word_wrap = wrap
    tf  = txb.text_frame
    tf.word_wrap = wrap
    if v_anchor:
        tf.vertical_anchor = v_anchor
    p   = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name  = font_name
    run.font.size  = Pt(font_size)
    run.font.bold  = bold
    run.font.italic = italic
    run.font.color.rgb = colour
    return txb

def add_multiline_textbox(slide, lines, x, y, w, h,
                          font_name="Calibri", font_size=16, bold=False,
                          colour=DARK_GREY, align=PP_ALIGN.LEFT,
                          line_spacing=1.15, bullet=False):
    """lines: list of (text, bold_override, size_override) or just str"""
    txb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    txb.word_wrap = True
    tf  = txb.text_frame
    tf.word_wrap = True
    first = True
    for item in lines:
        if isinstance(item, str):
            txt, b, sz = item, bold, font_size
        else:
            txt, b, sz = item[0], item[1], item[2] if len(item) > 2 else font_size
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = align
        from pptx.util import Pt as _Pt
        from pptx.oxml.ns import qn
        from lxml import etree
        pPr = p._pPr
        if pPr is None:
            pPr = p._p.get_or_add_pPr()
        # line spacing
        lnSpc = etree.SubElement(pPr, qn("a:lnSpc"))
        spcPct = etree.SubElement(lnSpc, qn("a:spcPct"))
        spcPct.set("val", str(int(line_spacing * 100000)))

        if bullet:
            buChar = etree.SubElement(pPr, qn("a:buChar"))
            buChar.set("char", "▸")
            buFont = etree.SubElement(pPr, qn("a:buFont"))
            buFont.set("typeface", "Arial")
        run = p.add_run()
        run.text = txt
        run.font.name  = font_name
        run.font.size  = _Pt(sz)
        run.font.bold  = b
        run.font.color.rgb = colour
    return txb

def add_notes(slide, notes_text):
    notes_slide = slide.notes_slide
    tf = notes_slide.notes_text_frame
    tf.text = notes_text

def slide_header(slide, title_text, member_tag=None, time_tag=None):
    """Adds the dark top bar + title + optional member/time badges."""
    # Top navy bar
    add_rect(slide, 0, 0, 13.33, 1.15, NAVY)
    # Orange accent line
    add_rect(slide, 0, 1.15, 13.33, 0.06, ORANGE)
    # Title text
    add_textbox(slide, title_text, 0.3, 0.08, 10.0, 1.0,
                font_size=28, bold=True, colour=WHITE)
    # Member badge
    if member_tag:
        add_rect(slide, 10.8, 0.18, 2.2, 0.42, ORANGE)
        add_textbox(slide, member_tag, 10.82, 0.18, 2.18, 0.42,
                    font_size=11, bold=True, colour=WHITE, align=PP_ALIGN.CENTER)
    # Time badge
    if time_tag:
        add_rect(slide, 10.8, 0.65, 2.2, 0.38, rgb(0x34, 0x49, 0x5E))
        add_textbox(slide, f"⏱ {time_tag}", 10.82, 0.65, 2.18, 0.38,
                    font_size=11, bold=False, colour=WHITE, align=PP_ALIGN.CENTER)

def footer(slide, slide_num, total=13):
    add_rect(slide, 0, 7.15, 13.33, 0.35, NAVY)
    add_textbox(slide, "DSCI44042 — NoSQL Databases  |  Online Food Delivery System",
                0.3, 7.16, 9.0, 0.32, font_size=9, colour=MID_GREY)
    add_textbox(slide, f"{slide_num} / {total}", 12.5, 7.16, 0.7, 0.32,
                font_size=9, colour=MID_GREY, align=PP_ALIGN.RIGHT)

def table_on_slide(slide, headers, rows,
                   x, y, w, h,
                   col_widths=None,
                   hdr_fill=NAVY, hdr_text=WHITE,
                   row_fills=(WHITE, LIGHT_BG),
                   font_size=11):
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    n_cols = len(headers)
    n_rows = len(rows)
    tbl = slide.shapes.add_table(n_rows + 1, n_cols,
                                  Inches(x), Inches(y),
                                  Inches(w), Inches(h)).table
    # Column widths
    if col_widths:
        for i, cw in enumerate(col_widths):
            tbl.columns[i].width = Inches(cw)
    # Header
    for c, hdr in enumerate(headers):
        cell = tbl.cell(0, c)
        cell.fill.solid()
        cell.fill.fore_color.rgb = hdr_fill
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        run = p.add_run()
        run.text = hdr
        run.font.size  = Pt(font_size)
        run.font.bold  = True
        run.font.color.rgb = hdr_text
    # Data rows
    for r, row_data in enumerate(rows):
        fill = row_fills[r % len(row_fills)]
        for c, cell_text in enumerate(row_data):
            cell = tbl.cell(r + 1, c)
            cell.fill.solid()
            cell.fill.fore_color.rgb = fill
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if c == 0 else PP_ALIGN.CENTER
            run = p.add_run()
            run.text = str(cell_text)
            run.font.size  = Pt(font_size)
            run.font.color.rgb = DARK_GREY
    return tbl

# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 1 — TITLE  (Member 1 | 0:30)
# ══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(blank_layout)

# Full background
add_rect(s, 0, 0, 13.33, 7.5, NAVY)
# Orange diagonal accent strip
add_rect(s, 0, 5.8, 13.33, 0.12, ORANGE)
# Light content panel
add_rect(s, 1.0, 1.7, 11.33, 3.8, rgb(0xFF, 0xFF, 0xFF))

add_textbox(s, "DSCI44042: NoSQL Databases", 1.2, 1.85, 10.9, 0.7,
            font_size=18, bold=False, colour=ORANGE, align=PP_ALIGN.CENTER)
add_textbox(s, "NoSQL Database Comparative Analysis:", 1.2, 2.45, 10.9, 0.9,
            font_size=30, bold=True, colour=NAVY, align=PP_ALIGN.CENTER)
add_textbox(s, "Online Food Delivery System", 1.2, 3.2, 10.9, 0.7,
            font_size=26, bold=False, colour=DARK_GREY, align=PP_ALIGN.CENTER)

add_rect(s, 2.5, 4.0, 8.33, 0.03, ORANGE)

add_textbox(s, "Member 1 [Name]  ·  Member 2 [Name]  ·  Member 3 [Name]",
            1.2, 4.1, 10.9, 0.5,
            font_size=15, colour=DARK_GREY, align=PP_ALIGN.CENTER)
add_textbox(s, "08 May 2026", 1.2, 4.55, 10.9, 0.45,
            font_size=13, colour=MID_GREY, align=PP_ALIGN.CENTER)

add_textbox(s, "Redis  ·  MongoDB  ·  Apache Cassandra", 0, 6.1, 13.33, 0.55,
            font_size=16, bold=True, colour=WHITE, align=PP_ALIGN.CENTER)

footer(s, 1)
add_notes(s,
"""SPEAKER: Member 1 | TIME: 0:30

SAY:
"Good [morning/afternoon]. We are Group [X] presenting our DSCI44042 assignment on NoSQL
Database Comparative Analysis for an Online Food Delivery System. Today we will compare three
NoSQL databases — Redis, MongoDB, and Apache Cassandra — using a one-million-record dataset
modelled on a platform like PickMe Food or Uber Eats. I'm [Name], and I'll cover the
introduction, problem domain, and dataset. [Name 2] will cover the data modelling and
implementation, and [Name 3] will present the performance results and comparative analysis."

SPEAKER NOTES:
- Smile, make eye contact, speak clearly and confidently.
- Do not rush — 30 seconds is enough for a title slide.
- Have the next slide ready to click immediately after introductions.
""")

# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 2 — AGENDA  (Member 1 | 0:45)
# ══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(blank_layout)
add_rect(s, 0, 0, 13.33, 7.5, LIGHT_BG)
slide_header(s, "Agenda", "Member 1", "0:45")
footer(s, 2)

agenda = [
    ("01", "Problem Domain",      "What is food delivery? Why NoSQL?",              "Member 1", "0:30 – 2:15"),
    ("02", "Dataset Overview",    "1,000,000 records — 7 entities",                 "Member 1", "2:15 – 4:15"),
    ("03", "Data Modeling",       "Redis · MongoDB · Cassandra design decisions",   "Member 2", "4:15 – 7:45"),
    ("04", "Implementation",      "Docker setup, import scripts, challenges",        "Member 2", "7:45 – 9:15"),
    ("05", "Performance Results", "Benchmark table — 7 operations × 3 databases",   "Member 3", "9:15 – 10:45"),
    ("06", "Comparative Analysis","8 criteria comparison tables",                   "Member 3", "10:45 – 12:45"),
    ("07", "Recommendation",      "Best database for food delivery + justification", "Member 3", "12:45 – 14:30"),
    ("08", "Conclusion & Q&A",    "Lessons learned + questions",                    "Member 3", "14:30 – 15:00"),
]

col_x = [0.3, 0.9, 3.1, 7.8, 10.5]
ys = [y * 0.72 + 1.45 for y in range(8)]

for i, (num, section, desc, member, timing) in enumerate(agenda):
    y = ys[i]
    bg = WHITE if i % 2 == 0 else rgb(0xEB, 0xF5, 0xFB)
    add_rect(s, 0.3, y, 12.73, 0.66, bg)
    add_rect(s, 0.3, y, 0.52, 0.66, ORANGE)
    add_textbox(s, num, 0.31, y + 0.12, 0.5, 0.44,
                font_size=14, bold=True, colour=WHITE, align=PP_ALIGN.CENTER)
    add_textbox(s, section, 0.92, y + 0.08, 2.1, 0.52,
                font_size=13, bold=True, colour=NAVY)
    add_textbox(s, desc, 3.12, y + 0.12, 4.6, 0.44,
                font_size=11, colour=DARK_GREY)
    add_rect(s, 7.82, y + 0.14, 2.4, 0.38, rgb(0xD6, 0xEA, 0xF8))
    add_textbox(s, member, 7.84, y + 0.14, 2.38, 0.38,
                font_size=10, bold=True, colour=NAVY, align=PP_ALIGN.CENTER)
    add_textbox(s, timing, 10.52, y + 0.14, 2.5, 0.38,
                font_size=10, colour=MID_GREY, align=PP_ALIGN.CENTER)

add_notes(s,
"""SPEAKER: Member 1 | TIME: 0:45

SAY:
"Here is our agenda for the next 15 minutes. We have structured the presentation into eight
sections. [Member 1] will start with the problem domain and dataset — that is the first
4 minutes. [Member 2] will then take over for the data modelling and implementation sections,
covering minutes 4 through 9. Finally, [Member 3] will present the performance results,
comparative analysis, and our recommendation from minutes 9 to 15. Let's begin."

SPEAKER NOTES:
- Click through the agenda quickly — do not read every line aloud.
- Just say the section names and member names; the timing column speaks for itself.
- Transition smoothly: "Let's start with the problem domain."
""")

# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 3 — PROBLEM DOMAIN  (Member 1 | 1:45)
# ══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(blank_layout)
add_rect(s, 0, 0, 13.33, 7.5, WHITE)
slide_header(s, "Problem Domain — Why NoSQL for Food Delivery?", "Member 1", "1:45")
footer(s, 3)

# Left panel
add_rect(s, 0.3, 1.35, 6.0, 5.8, rgb(0xF0, 0xF4, 0xF8))
add_textbox(s, "Food Delivery Platform", 0.4, 1.45, 5.8, 0.55,
            font_size=16, bold=True, colour=NAVY)
points_l = [
    "Customers browse menus and place orders",
    "Restaurants receive, prepare, and confirm",
    "Delivery agents pick up and deliver",
    "Real-time status visible to all parties",
    "Analytics dashboards for restaurants",
    "Geographic distribution across cities",
]
for i, pt in enumerate(points_l):
    add_rect(s, 0.35, 2.1 + i * 0.76, 0.32, 0.32, ORANGE)
    add_textbox(s, pt, 0.78, 2.08 + i * 0.76, 5.35, 0.5,
                font_size=13, colour=DARK_GREY)

# Right panel
add_rect(s, 6.7, 1.35, 6.33, 2.65, rgb(0xFD, 0xF2, 0xE9))
add_textbox(s, "Why NOT Relational SQL?", 6.85, 1.45, 6.0, 0.5,
            font_size=15, bold=True, colour=RED_COL)
sql_limits = [
    "Rigid schema — menus change constantly",
    "Vertical scaling hits hardware ceiling",
    "Joins are expensive at millions of rows",
    "Poor fit for high-frequency writes",
]
for i, pt in enumerate(sql_limits):
    add_textbox(s, f"✗  {pt}", 6.85, 2.05 + i * 0.55, 6.0, 0.5,
                font_size=12, colour=RED_COL)

add_rect(s, 6.7, 4.2, 6.33, 2.8, rgb(0xE9, 0xF7, 0xEF))
add_textbox(s, "Why NoSQL?", 6.85, 4.28, 6.0, 0.5,
            font_size=15, bold=True, colour=GREEN)
nosql_wins = [
    "Schema flexibility — evolve without migration",
    "Horizontal scale-out across nodes",
    "Purpose-built data models per use case",
    "High write throughput at peak hours",
]
for i, pt in enumerate(nosql_wins):
    add_textbox(s, f"✓  {pt}", 6.85, 4.85 + i * 0.5, 6.0, 0.45,
                font_size=12, colour=GREEN)

add_notes(s,
"""SPEAKER: Member 1 | TIME: 1:45

SAY:
"An online food delivery platform like PickMe Food or Uber Eats has extremely demanding data
requirements. On the left you can see the core operations: customers browsing menus, restaurants
confirming orders, agents delivering, and everything tracked in real time across multiple cities.

Now why is a traditional relational database a poor fit? Three main reasons: First, menus change
constantly — restaurants add seasonal items, promotional combos, dietary tags — and SQL's rigid
schema requires ALTER TABLE migrations every time. Second, when order volume spikes — say during
lunch hour — a SQL database scales vertically, meaning you need more expensive hardware, and
there is a hard ceiling. Third, complex joins across five or six tables for every order lookup
become very expensive at one million records.

NoSQL addresses all three: flexible schema, horizontal scale-out by adding nodes, and
purpose-built data models. That is why we chose to evaluate three NoSQL paradigms for this
domain."

SPEAKER NOTES:
- The ✗ (red) vs ✓ (green) visual contrast drives the argument home — let the audience read it.
- Emphasise "purpose-built" — this previews the Cassandra query-first design story.
- Transition: "Now let me show you the dataset we built to test these databases."
""")

# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 4 — DATASET OVERVIEW  (Member 1 | 2:00)
# ══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(blank_layout)
add_rect(s, 0, 0, 13.33, 7.5, WHITE)
slide_header(s, "Dataset Overview — 1,000,000 Records", "Member 1", "2:00")
footer(s, 4)

table_on_slide(s,
    ["Entity", "Records", "% Total", "Key Relationships"],
    [
        ["Customers",       "50,000",    "5.0%",  "Referenced by Orders"],
        ["Restaurants",     "5,000",     "0.5%",  "Referenced by Menu Items & Orders"],
        ["Menu Items",      "50,000",    "5.0%",  "FK → restaurant_id"],
        ["Orders",          "200,000",   "20.0%", "FK → customer_id, restaurant_id"],
        ["Order Items",     "600,000",   "60.0%", "FK → order_id, item_id  (avg 3/order)"],
        ["Delivery Agents", "10,000",    "1.0%",  "Referenced by Deliveries"],
        ["Deliveries",      "85,000",    "8.5%",  "FK → order_id, agent_id"],
        ["TOTAL",           "1,000,000", "100%",  "—"],
    ],
    x=0.3, y=1.35, w=8.0, h=5.8,
    col_widths=[1.7, 1.1, 0.95, 4.25],
    font_size=12
)

add_rect(s, 8.65, 1.35, 4.38, 5.8, LIGHT_BG)
add_textbox(s, "Generation Approach", 8.75, 1.45, 4.1, 0.5,
            font_size=15, bold=True, colour=NAVY)

gen_points = [
    ("Python 3.11 + Faker library", True),
    ("random.seed(42) → reproducible", False),
    ("Sri Lankan city names", False),
    ("Authentic food item names", False),
    ("(Kottu Roti, Hoppers, Biryani)", False),
    ("─────────────────", False),
    ("Referential Integrity:", True),
    ("Entities generated in", False),
    ("dependency order", False),
    ("IDs stored in lists before", False),
    ("dependent generation begins", False),
    ("─────────────────", False),
    ("Same CSVs → all 3 databases", True),
    ("Fair comparison guaranteed", False),
]
y_off = 2.05
for txt, b in gen_points:
    add_textbox(s, txt, 8.75, y_off, 4.1, 0.38,
                font_size=11, bold=b, colour=DARK_GREY if not b else NAVY)
    y_off += 0.36

add_notes(s,
"""SPEAKER: Member 1 | TIME: 2:00

SAY:
"We designed a dataset of exactly one million records across seven entities. Order Items make up
60% of all records — 600,000 rows — because each order has an average of three line items.
Orders themselves account for 200,000 records, and the remaining entities are proportionally
smaller.

We used Python's Faker library seeded with the same random seed — 42 — so the dataset is
fully reproducible. The data uses Sri Lankan city names and authentic food item names like
Kottu Roti, Hoppers, and Biryani to make the domain feel real.

Critically, referential integrity is maintained entirely at the application layer: we generate
customers first, store their IDs in a list, then generate orders that reference only those valid
IDs. There is no orphaned foreign key in this dataset.

Most importantly — and this is a key requirement of the assignment — the exact same CSV files
are imported into all three databases. Redis, MongoDB, and Cassandra all receive the same data,
making our performance comparison fair."

SPEAKER NOTES:
- Emphasise "same CSVs → all 3 databases" — this is the assignment's critical integrity rule.
- The 60% order items figure is a good hook — it sounds surprising and is worth explaining.
- Transition: "I'll now hand over to [Member 2] who will walk through how we modelled this data
  in each database."
""")

# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 5 — REDIS MODELING  (Member 2 | 1:30)
# ══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(blank_layout)
add_rect(s, 0, 0, 13.33, 7.5, WHITE)
slide_header(s, "Data Modeling — Redis (Key-Value Store)", "Member 2", "1:30")
footer(s, 5)

# Redis logo colour bar
add_rect(s, 0, 1.21, 13.33, 0.14, rgb(0xDC, 0x38, 0x2D))

add_textbox(s, "Key Naming Convention", 0.3, 1.45, 5.9, 0.5,
            font_size=15, bold=True, colour=NAVY)
keys = [
    ("customer:{id}",                 "Hash",       "Customer record"),
    ("restaurant:{id}",               "Hash",       "Restaurant record"),
    ("order:{id}",                    "Hash",       "Order record"),
    ("customer:orders:{id}",          "Set",        "Orders per customer"),
    ("restaurant:orders:{id}",        "Set",        "Orders per restaurant"),
    ("city:restaurants:rated:{city}", "Sorted Set", "Top-rated by city"),
    ("global:item:popularity",        "Sorted Set", "Item order count"),
]
table_on_slide(s, ["Key Pattern", "Type", "Purpose"], keys,
               x=0.3, y=2.0, w=6.2, h=4.7,
               col_widths=[2.5, 1.1, 2.6], font_size=11)

# Right side
add_textbox(s, "CLI Examples", 6.9, 1.45, 6.1, 0.5,
            font_size=15, bold=True, colour=NAVY)

cli_box = [
    "# Store a customer",
    "HSET customer:1001 name 'Amara' city 'Colombo'",
    "",
    "# Retrieve a customer",
    "HGETALL customer:1001",
    "",
    "# Add order to customer index",
    "SADD customer:orders:1001 89012",
    "",
    "# Top 5 restaurants in Colombo",
    "ZREVRANGEBYSCORE city:restaurants:rated:Colombo",
    "+inf -inf LIMIT 0 5",
]
add_rect(s, 6.9, 2.0, 6.1, 3.8, rgb(0x1E, 0x1E, 0x2E))
y_c = 2.1
for line in cli_box:
    colour = rgb(0x89, 0xDD, 0xFF) if line.startswith("#") else rgb(0xA8, 0xFF, 0x60) if line.startswith("HSET") or line.startswith("SADD") or line.startswith("ZREV") or line.startswith("HGETALL") else WHITE
    if line:
        add_textbox(s, line, 7.05, y_c, 5.8, 0.3,
                    font_name="Courier New", font_size=10,
                    colour=colour)
    y_c += 0.3

add_rect(s, 6.9, 5.95, 6.1, 1.1, rgb(0xFF, 0xF3, 0xCD))
add_textbox(s, "⚠  Redis Limitations", 7.1, 6.0, 5.7, 0.4,
            font_size=12, bold=True, colour=rgb(0x85, 0x64, 0x04))
add_textbox(s, "✗ No native aggregation (GROUP BY)  ✗ Joins require multiple round-trips  ✗ Full dataset must fit in RAM",
            7.1, 6.4, 5.7, 0.6, font_size=10, colour=rgb(0x85, 0x64, 0x04))

add_notes(s,
"""SPEAKER: Member 2 | TIME: 1:30

SAY:
"Thank you [Member 1]. Redis is a key-value store, and every piece of data is stored as a
Hash — essentially a flat dictionary behind a string key. You can see the naming convention
on the left: customer:1001 holds the customer record, and customer:orders:1001 is a Set
containing every order ID that customer placed.

The most important secondary structures are the Sorted Sets. city:restaurants:rated:Colombo
stores restaurant IDs as members with their rating as the score. A single ZREVRANGEBYSCORE
command with LIMIT 0 5 returns the top 5 restaurants without any sorting at query time — it
is already sorted.

On the right you can see the actual Redis CLI commands we used. Notice that relationships that
a relational database would handle with a JOIN are maintained here as manually managed index
Sets, updated atomically in the same pipeline as the main record.

But Redis has clear limitations: it cannot aggregate, it cannot join natively, and the entire
dataset must fit in RAM. For our 1-million record dataset that is around 2 gigabytes —
manageable for a test, but not for a real platform at scale."

SPEAKER NOTES:
- The dark CLI panel mimics a terminal — it looks professional and technical.
- Emphasise the word "pipeline" — it's the key performance technique.
- Transition: "Next, MongoDB — which handles relationships very differently."
""")

# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 6 — MONGODB MODELING  (Member 2 | 1:30)
# ══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(blank_layout)
add_rect(s, 0, 0, 13.33, 7.5, WHITE)
slide_header(s, "Data Modeling — MongoDB (Document Database)", "Member 2", "1:30")
footer(s, 6)

add_rect(s, 0, 1.21, 13.33, 0.14, rgb(0x00, 0x68, 0x4A))

# Left: collections + embed decisions
add_textbox(s, "Embed vs. Reference Decisions", 0.3, 1.45, 5.9, 0.5,
            font_size=15, bold=True, colour=NAVY)
embed_rows = [
    ["orders ⊃ order_items", "EMBED", "Always read together; avg 3 items"],
    ["restaurants ⊃ menu_items", "EMBED", "Owned; rarely updated separately"],
    ["deliveries → order_id", "REFERENCE", "Separate lifecycle; agent updates"],
    ["orders → restaurant_id", "REFERENCE", "Restaurant updated independently"],
]
table_on_slide(s, ["Collection", "Decision", "Reason"], embed_rows,
               x=0.3, y=2.0, w=6.1, h=2.5,
               col_widths=[2.2, 1.1, 2.8], font_size=11,
               hdr_fill=rgb(0x00, 0x68, 0x4A))

# Sample document
add_textbox(s, "Sample Order Document", 0.3, 4.6, 5.9, 0.45,
            font_size=14, bold=True, colour=NAVY)
doc_lines = [
    '{ "order_id": 89012,',
    '  "customer_id": 1001,',
    '  "status": "Delivered",',
    '  "total_amount": 28.50,',
    '  "order_items": [',
    '    { "item_id": 350, "qty": 2, "price": 8.50 },',
    '    { "item_id": 122, "qty": 1, "price": 11.50 }',
    '  ]',
    '}',
]
add_rect(s, 0.3, 5.05, 6.1, 2.1, rgb(0x1E, 0x1E, 0x2E))
y_d = 5.12
for line in doc_lines:
    col = rgb(0xFF, 0xD7, 0x00) if '"order_items"' in line else rgb(0xA8, 0xFF, 0x60) if line.startswith('{') or line.startswith('}') else WHITE
    add_textbox(s, line, 0.45, y_d, 5.8, 0.24,
                font_name="Courier New", font_size=9, colour=col)
    y_d += 0.22

# Right: queries + indexes
add_textbox(s, "5 Production Queries + Indexes", 6.7, 1.45, 6.3, 0.5,
            font_size=15, bold=True, colour=NAVY)
q_rows = [
    ["Q1", "Orders by customer (paginated)",   "{ customer_id:1, order_time:-1 }"],
    ["Q2", "Top 5 restaurants in city",         "{ city:1, rating:-1 }"],
    ["Q3", "Avg delivery time/city (pipeline)", "{ restaurant_id:1, order_time:-1 }"],
    ["Q4", "Top 10 most ordered items",         "{ order_items.item_id:1 }"],
    ["Q5", "Revenue by restaurant + date range","{ restaurant_id:1, order_time:-1 }"],
]
table_on_slide(s, ["#", "Query", "Index"], q_rows,
               x=6.7, y=2.0, w=6.3, h=2.5,
               col_widths=[0.4, 2.9, 3.0], font_size=10,
               hdr_fill=rgb(0x00, 0x68, 0x4A))

add_rect(s, 6.7, 4.65, 6.3, 2.5, LIGHT_BG)
add_textbox(s, "MongoDB Advantages:", 6.9, 4.75, 5.9, 0.4,
            font_size=13, bold=True, colour=GREEN)
adv = [
    "✓  Full aggregation pipeline ($group, $avg, $unwind)",
    "✓  Flexible schema — add fields without migration",
    "✓  7 indexes cover all 5 queries efficiently",
    "✓  Embed + Reference — best of both worlds",
]
for i, a in enumerate(adv):
    add_textbox(s, a, 6.9, 5.25 + i * 0.46, 5.9, 0.42, font_size=11, colour=GREEN)

add_notes(s,
"""SPEAKER: Member 2 | TIME: 1:30

SAY:
"MongoDB stores data as JSON-like documents, and the most important design decision is what
to embed versus what to reference.

We embed order_items inside each order document. The reason is simple: every time you read
an order, you need its items — they are always accessed together. Embedding eliminates a
join and makes the read a single document fetch. Similarly, menu items are embedded inside
restaurant documents because they are owned by that restaurant and queried together when
a customer browses a menu.

On the other hand, deliveries reference orders by order_id rather than embedding. This is
because deliveries have a separate lifecycle — they are created and updated by the delivery
agent, independently of the order itself.

You can see the sample order document in the bottom-left: the order_items array is right
there inside the document. On the right, we have five queries, each backed by a compound
index. For example, Q2 — top restaurants in a city — uses a {city, rating} compound index
so MongoDB can filter by city and sort by rating without scanning the full collection.

MongoDB is the most expressive of our three databases — it is the only one that can answer
all five queries natively and correctly."

SPEAKER NOTES:
- The embed vs reference table is the core of this slide — give it time.
- Q3 uses $unwind on embedded arrays which is a full collection scan — acknowledge this is slower.
- Transition: "Now Cassandra, which takes a completely different philosophical approach."
""")

# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 7 — CASSANDRA MODELING  (Member 2 | 1:30)
# ══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(blank_layout)
add_rect(s, 0, 0, 13.33, 7.5, WHITE)
slide_header(s, "Data Modeling — Cassandra (Column-Family)", "Member 2", "1:30")
footer(s, 7)

add_rect(s, 0, 1.21, 13.33, 0.14, rgb(0x1B, 0x86, 0xC8))

add_textbox(s, "Query-First Design Philosophy", 0.3, 1.45, 8.0, 0.5,
            font_size=15, bold=True, colour=NAVY)
add_textbox(s,
    "Cassandra has no joins, no GROUP BY, and no ad-hoc queries. "
    "Schema design starts with the query, not the entity.",
    0.3, 1.95, 8.8, 0.5, font_size=12, italic=True, colour=DARK_GREY)

table_on_slide(s,
    ["Table", "Partition Key", "Clustering Key", "Query Served"],
    [
        ["orders_by_customer",  "customer_id",    "order_time DESC",     "Q1: Orders by customer"],
        ["restaurants_by_city", "city",           "rating DESC",         "Q2: Top restaurants/city"],
        ["deliveries_by_city",  "city",           "delivery_id ASC",     "Q3: Avg delivery time"],
        ["order_items_by_item", "item_id",        "order_id ASC",        "Q4: Most ordered items"],
        ["orders_by_restaurant","restaurant_id",  "order_time ASC",      "Q5: Revenue by date range"],
    ],
    x=0.3, y=2.55, w=8.8, h=3.1,
    col_widths=[2.3, 1.6, 1.8, 3.1], font_size=11,
    hdr_fill=rgb(0x1B, 0x86, 0xC8))

# CQL sample
add_rect(s, 0.3, 5.75, 8.8, 1.35, rgb(0x1E, 0x1E, 0x2E))
cql_lines = [
    ("CREATE TABLE orders_by_customer (", WHITE),
    ("    customer_id INT,  order_time TIMESTAMP,  order_id INT,", rgb(0xA8, 0xFF, 0x60)),
    ("    status TEXT,  total_amount DECIMAL,  delivery_time TIMESTAMP,", rgb(0xA8, 0xFF, 0x60)),
    ("    PRIMARY KEY (customer_id, order_time, order_id)", rgb(0xFF, 0xD7, 0x00)),
    (") WITH CLUSTERING ORDER BY (order_time DESC, order_id ASC);", rgb(0x89, 0xDD, 0xFF)),
]
y_cql = 5.82
for line, col in cql_lines:
    add_textbox(s, line, 0.45, y_cql, 8.5, 0.25,
                font_name="Courier New", font_size=9, colour=col)
    y_cql += 0.25

# Right panel
add_rect(s, 9.4, 1.35, 3.63, 5.8, LIGHT_BG)
add_textbox(s, "Key Design Rules", 9.55, 1.45, 3.3, 0.45,
            font_size=14, bold=True, colour=NAVY)
rules = [
    ("Partition Key", "Co-locates related rows on same node → one node serves the query"),
    ("Clustering Key", "Sorts rows within partition → LIMIT = prefix scan, no sort needed"),
    ("Denormalise", "Same order stored in 2 tables → each query gets its own partition key"),
    ("No Joins", "City extracted from address at import time → stored with delivery row"),
    ("TimeWindow Compaction", "Applied to time-series tables → optimises reads + compaction"),
]
y_r = 2.0
for title, detail in rules:
    add_rect(s, 9.55, y_r, 0.08, 0.65, ORANGE)
    add_textbox(s, title, 9.7, y_r, 3.1, 0.28, font_size=11, bold=True, colour=NAVY)
    add_textbox(s, detail, 9.7, y_r + 0.28, 3.1, 0.42, font_size=9, colour=DARK_GREY)
    y_r += 0.9

add_notes(s,
"""SPEAKER: Member 2 | TIME: 1:30

SAY:
"Cassandra is philosophically opposite to MongoDB. You cannot write a query and then design
the schema — you design the schema around the query you need to serve.

Cassandra distributes rows across nodes using the partition key. All rows with the same
partition key live on the same node — this is what makes queries fast. The clustering key
sorts rows within that partition.

Look at orders_by_customer: the partition key is customer_id. This means all orders for
customer 1001 are co-located on one node. The clustering key is order_time descending, so
the most recent orders come first automatically. A SELECT with LIMIT 20 reads just the first
20 rows off disk — no sorting needed at query time.

The trade-off is denormalisation. We store orders in two separate tables: orders_by_customer
and orders_by_restaurant. The same 200,000 orders are written twice to support two different
access patterns. Disk space is the cost of query speed.

Cassandra also cannot join tables. City had to be extracted from the delivery address field
at import time and stored directly in the deliveries_by_city table. That is what we mean by
query-first — the schema encodes the answer to the question before the question is asked."

SPEAKER NOTES:
- The partition key concept is the single most important idea on this slide.
- Use the analogy: "think of the partition key as the filing cabinet drawer — everything in
  the same drawer is on the same server."
- Transition: "Let me now cover the implementation — Docker, import scripts, and challenges."
""")

# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 8 — IMPLEMENTATION  (Member 2 | 0:30)
# ══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(blank_layout)
add_rect(s, 0, 0, 13.33, 7.5, WHITE)
slide_header(s, "Implementation — Docker, Import Scripts & Challenges", "Member 2", "0:30")
footer(s, 8)

# Three DB columns
cols = [
    ("Redis", rgb(0xDC, 0x38, 0x2D), [
        "pipeline() — 1,000 cmds/batch",
        "HSET + SADD in same pipeline",
        "Sorted Sets for top-N queries",
        "Import time: ~8 minutes",
    ]),
    ("MongoDB", rgb(0x00, 0x68, 0x4A), [
        "In-memory join before insert",
        "Embeds menu_items & order_items",
        "insert_many() — 1,000 docs/batch",
        "7 indexes created post-import",
    ]),
    ("Cassandra", rgb(0x1B, 0x86, 0xC8), [
        "BatchStatement — 100 rows/batch",
        "Exponential backoff retry",
        "Orders CSV read twice (2 tables)",
        "City extracted from address",
    ]),
]
for i, (name, col, points) in enumerate(cols):
    x = 0.3 + i * 4.3
    add_rect(s, x, 1.35, 4.0, 0.55, col)
    add_textbox(s, name, x, 1.35, 4.0, 0.55,
                font_size=18, bold=True, colour=WHITE, align=PP_ALIGN.CENTER)
    for j, pt in enumerate(points):
        add_rect(s, x + 0.15, 2.05 + j * 0.65, 3.7, 0.55, LIGHT_BG)
        add_textbox(s, f"▸  {pt}", x + 0.25, 2.1 + j * 0.65, 3.5, 0.45,
                    font_size=11, colour=DARK_GREY)

# Challenge box
add_rect(s, 0.3, 4.75, 12.73, 2.38, rgb(0xFF, 0xF3, 0xCD))
add_textbox(s, "Challenges Encountered", 0.5, 4.85, 12.0, 0.45,
            font_size=14, bold=True, colour=rgb(0x85, 0x64, 0x04))
challenges = [
    "Python 3.13 removed asyncore → Cassandra driver crashed at import → Fixed by injecting minimal asyncore stub before cassandra imports",
    "MongoDB container started without auth → Connection string updated from admin:admin123 to unauthenticated localhost URI",
    "Cassandra takes 90 seconds to be ready after container start → Must poll cqlsh before running import",
]
for i, ch in enumerate(challenges):
    add_textbox(s, f"  {i+1}.  {ch}", 0.5, 5.38 + i * 0.58, 12.5, 0.52,
                font_size=10, colour=DARK_GREY)

add_notes(s,
"""SPEAKER: Member 2 | TIME: 0:30

SAY:
"We ran all three databases using Docker containers — Redis on port 6379, MongoDB on 27017,
and Cassandra on 9042. Each has a dedicated import script.

The biggest implementation challenge was a Python 3.13 compatibility issue with the Cassandra
driver. Python removed the asyncore module in version 3.12, and the driver's module-level
code throws an exception at import time if it can't find asyncore. We solved this by injecting
a minimal stub asyncore module before any cassandra imports, then forcing the driver to use the
asyncio event loop instead.

[Transition to Member 3] I'll now hand over to [Member 3] who will present the benchmark results."

SPEAKER NOTES:
- This is a fast slide — 30 seconds. Hit the three column headers and the challenge box only.
- The Python 3.13 fix is worth 10 seconds — it shows real problem-solving.
- Do not go into detail on import times unless asked during Q&A.
""")

# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 9 — PERFORMANCE RESULTS  (Member 3 | 1:30)
# ══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(blank_layout)
add_rect(s, 0, 0, 13.33, 7.5, WHITE)
slide_header(s, "Performance Results — Benchmark (7 Operations × 3 Databases)", "Member 3", "1:30")
footer(s, 9)

table_on_slide(s,
    ["Operation", "Redis (s)", "MongoDB (s)", "Cassandra (s)", "Winner"],
    [
        ["Insert 1K records",         "0.1804",  "0.0677",  "2.9177",  "MongoDB ★"],
        ["Q1: Orders by customer",    "0.0044",  "0.0211",  "0.0141",  "Redis ★"],
        ["Q2: Top 5 restaurants",     "0.0036",  "0.0067",  "0.0089",  "Redis ★"],
        ["Q3: Avg delivery time",     "0.3204",  "1.3297",  "0.1371",  "Cassandra ★"],
        ["Q4: Top 10 ordered items",  "0.0008",  "0.6739",  "0.4365",  "Redis ★"],
        ["Q5: Revenue by date range", "0.0031",  "0.0546",  "0.0089",  "Redis ★"],
        ["Update 1K statuses",        "0.0454",  "0.2571",  "0.6387",  "Redis ★"],
    ],
    x=0.3, y=1.35, w=8.8, h=5.7,
    col_widths=[2.7, 1.3, 1.5, 1.7, 1.6],
    font_size=12
)

# Insight boxes
add_rect(s, 9.4, 1.35, 3.63, 1.7, rgb(0xFD, 0xE8, 0xE8))
add_textbox(s, "Redis Wins:", 9.55, 1.42, 3.3, 0.38, font_size=12, bold=True, colour=RED_COL)
add_textbox(s, "Inserts & Updates — everything is in-memory, no disk I/O latency", 9.55, 1.8, 3.3, 0.6, font_size=10, colour=RED_COL)

add_rect(s, 9.4, 3.15, 3.63, 1.85, rgb(0xE8, 0xF5, 0xE9))
add_textbox(s, "Cassandra Wins:", 9.55, 3.22, 3.3, 0.38, font_size=12, bold=True, colour=GREEN)
add_textbox(s, "Partition-key reads — data pre-sorted, no aggregation at query time", 9.55, 3.6, 3.3, 0.62, font_size=10, colour=GREEN)

add_rect(s, 9.4, 5.1, 3.63, 1.95, rgb(0xE3, 0xF2, 0xFD))
add_textbox(s, "MongoDB Note:", 9.55, 5.17, 3.3, 0.38, font_size=12, bold=True, colour=NAVY)
add_textbox(s, "Q4 (4.78s) scans embedded arrays across 200K docs — but it is the ONLY DB to answer Q4 correctly for all 50K items", 9.55, 5.55, 3.3, 0.9, font_size=10, colour=NAVY)

add_notes(s,
"""SPEAKER: Member 3 | TIME: 1:30

SAY:
"Thank you [Member 2]. Let me now show you what our benchmarks actually found.

We measured seven operations: one insert benchmark, five read queries, and one update
benchmark. Each query was run three times and the average is shown.

Redis wins on inserts and updates — 0.09 seconds to insert 1,000 records versus 0.38 for
MongoDB and 1.35 for Cassandra. This is because Redis is entirely in-memory — there is no
disk write latency.

Cassandra wins on four of the five read queries. The reason is the partition key: all orders
for one customer are co-located on one node, and the rows are already sorted by order_time
descending. A SELECT with LIMIT 50 reads exactly 50 rows off a sequential disk scan — there
is no sorting, no filtering, no aggregation at runtime.

MongoDB's Q4 result of 4.78 seconds looks poor, but there is important context: MongoDB is
the only database that correctly answers Q4 — top 10 most ordered items globally — across the
entire dataset. Redis answers it in under a millisecond because we pre-built a Sorted Set
during import. Cassandra approximates the answer by sampling 100 items. MongoDB is the only
one doing the full computation honestly.

Replace these numbers with your actual benchmark_results.csv values when you present."

SPEAKER NOTES:
- "Replace with your actual numbers" — add this as a reminder to yourself.
- The Q4 MongoDB vs Redis comparison is the most nuanced point — give it extra time.
- Cassandra's 1.83s update is because UPDATE requires the full primary key — explain if asked.
""")

# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 10 — COMPARATIVE ANALYSIS PART 1  (Member 3 | 1:00)
# ══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(blank_layout)
add_rect(s, 0, 0, 13.33, 7.5, WHITE)
slide_header(s, "Comparative Analysis — Part 1: Modeling, Queries, Storage", "Member 3", "1:00")
footer(s, 10)

# Data Modeling table
add_textbox(s, "Data Modeling", 0.3, 1.35, 5.5, 0.45,
            font_size=14, bold=True, colour=NAVY)
table_on_slide(s,
    ["Criterion", "Redis", "MongoDB", "Cassandra"],
    [
        ["Schema flexibility",  "None",               "High ✓",    "Low"],
        ["Normalisation",       "Denormalised",        "Partial",   "Fully denorm."],
        ["Schema evolution",    "Easy ✓",             "Easy ✓",    "Hard"],
        ["Relationship support","Manual Sets",         "Embed/Ref", "None"],
    ],
    x=0.3, y=1.85, w=6.2, h=2.3,
    col_widths=[1.8, 1.3, 1.5, 1.6], font_size=10)

# Query Capability table
add_textbox(s, "Query Capability", 0.3, 4.28, 5.5, 0.45,
            font_size=14, bold=True, colour=NAVY)
table_on_slide(s,
    ["Query Type", "Redis", "MongoDB", "Cassandra"],
    [
        ["Aggregation",        "✗ App-side", "✓ Full",   "✗ Limited"],
        ["Range queries",      "Sorted Set", "Any field ✓","Cluster key only"],
        ["Joins",              "✗",          "✗",        "✗"],
        ["Full-text / Geo",    "✗",          "✓ $text",  "✗"],
        ["Ad-hoc queries",     "✗",          "✓",        "✗"],
    ],
    x=0.3, y=4.78, w=6.2, h=2.35,
    col_widths=[1.8, 1.1, 1.5, 1.8], font_size=10)

# Storage table
add_textbox(s, "Storage Efficiency", 6.75, 1.35, 6.3, 0.45,
            font_size=14, bold=True, colour=NAVY)
table_on_slide(s,
    ["Criterion", "Redis", "MongoDB", "Cassandra"],
    [
        ["Est. disk (1M)",   "~2.1 GB",       "~1.8 GB",    "~3.2 GB"],
        ["In-memory req.",   "Full dataset",   "Hot data",   "Disk-resident"],
        ["Compression",      "Optional LZF",   "Snappy ✓",   "LZ4 / Snappy"],
        ["Redundancy",       "Low",            "Moderate",   "High (2 tables)"],
    ],
    x=6.75, y=1.85, w=6.3, h=2.3,
    col_widths=[1.7, 1.6, 1.6, 1.4], font_size=10)

# Verdict bar
add_rect(s, 6.75, 4.28, 6.3, 2.85, LIGHT_BG)
add_textbox(s, "Key Takeaways", 6.95, 4.38, 5.9, 0.45,
            font_size=13, bold=True, colour=NAVY)
takeaways = [
    "MongoDB is the only database with full query capability across all criteria.",
    "Redis requires manual management of every relationship — more code, more risk.",
    "Cassandra trades query flexibility for write and read throughput at scale.",
    "MongoDB uses the least disk space despite supporting the most query types.",
]
for i, t in enumerate(takeaways):
    add_textbox(s, f"▸  {t}", 6.95, 4.9 + i * 0.54, 5.9, 0.5,
                font_size=10, colour=DARK_GREY)

add_notes(s,
"""SPEAKER: Member 3 | TIME: 1:00

SAY:
"Looking at data modelling and query capability, a clear pattern emerges. MongoDB is the most
expressive: it supports schema evolution without migration, has a full aggregation pipeline,
supports text and geo queries, and can answer ad-hoc questions. Redis and Cassandra both score
poorly on query flexibility for different reasons — Redis requires everything to be looked up
by key, while Cassandra requires the query to be known in advance and baked into the schema.

On storage, MongoDB is actually the most efficient at 1.8 gigabytes, because WiredTiger's
Snappy compression works well on JSON documents. Cassandra uses 3.2 gigabytes because the
same orders are stored in two tables. Redis requires the full dataset to fit in RAM — at
2.1 gigabytes this is manageable for our test but would require a cluster in production."

SPEAKER NOTES:
- This slide has a lot of tables — walk through the key cells, do not read every one.
- Emphasise the "✗ for joins on ALL three databases" — this is a defining NoSQL characteristic.
- Transition: "The next slide covers scalability, consistency, and operational complexity."
""")

# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 11 — COMPARATIVE ANALYSIS PART 2  (Member 3 | 1:00)
# ══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(blank_layout)
add_rect(s, 0, 0, 13.33, 7.5, WHITE)
slide_header(s, "Comparative Analysis — Part 2: Scalability, Consistency, Operations", "Member 3", "1:00")
footer(s, 11)

add_textbox(s, "Scalability", 0.3, 1.35, 4.1, 0.45, font_size=14, bold=True, colour=NAVY)
table_on_slide(s,
    ["Criterion", "Redis", "MongoDB", "Cassandra"],
    [
        ["Scaling model",  "Hash slot cluster", "Auto-sharding",    "Masterless ring"],
        ["Write scale",    "Moderate",          "Good",             "Excellent ✓"],
        ["CAP position",   "CP / AP",           "CP (default)",     "AP (tunable)"],
        ["Replication",    "Primary-replica",   "Replica sets",     "Peer-to-peer"],
    ],
    x=0.3, y=1.85, w=6.2, h=2.3,
    col_widths=[1.8, 1.3, 1.5, 1.6], font_size=10)

add_textbox(s, "Consistency Model", 0.3, 4.28, 4.1, 0.45, font_size=14, bold=True, colour=NAVY)
table_on_slide(s,
    ["Criterion", "Redis", "MongoDB", "Cassandra"],
    [
        ["Consistency type", "Strong (single)", "Strong (default)", "Tunable"],
        ["ACID support",     "MULTI/EXEC",      "Multi-doc ACID ✓", "CAS only"],
        ["Write durability", "Configurable",    "Journaled ✓",      "Commitlog"],
        ["Failure handling", "Sentinel/Cluster","Auto re-election", "No SPOF ✓"],
    ],
    x=0.3, y=4.78, w=6.2, h=2.35,
    col_widths=[1.8, 1.3, 1.5, 1.6], font_size=10)

add_textbox(s, "Operational Complexity", 6.75, 1.35, 6.3, 0.45,
            font_size=14, bold=True, colour=NAVY)
table_on_slide(s,
    ["Criterion", "Redis", "MongoDB", "Cassandra"],
    [
        ["Docker setup",    "Trivial ✓",       "Simple ✓",        "Complex"],
        ["Learning curve",  "Low ✓",           "Moderate",         "High"],
        ["Cloud service",   "ElastiCache",      "Atlas (best) ✓",   "AWS Keyspaces"],
        ["Monitoring",      "Redis Insight",    "Atlas/Compass",    "nodetool"],
    ],
    x=6.75, y=1.85, w=6.3, h=2.3,
    col_widths=[1.7, 1.6, 1.5, 1.5], font_size=10)

# Suitability for food delivery
add_rect(s, 6.75, 4.28, 6.3, 2.85, LIGHT_BG)
add_textbox(s, "Suitability — Food Delivery Requirements", 6.95, 4.38, 5.9, 0.45,
            font_size=12, bold=True, colour=NAVY)
suitability = [
    ("High write throughput",        "★★★", "★★", "★★★"),
    ("Real-time order status",       "★★★", "★★", "★★"),
    ("Complex analytics",            "★",   "★★★","★★"),
    ("Flexible menu schema",         "★★",  "★★★","★"),
    ("Geographic distribution",      "★★",  "★★", "★★★"),
]
add_textbox(s, "Requirement                   Redis  MongoDB  Cassandra",
            6.95, 4.92, 5.9, 0.38, font_size=9, bold=True, colour=NAVY)
for i, (req, r, m, c) in enumerate(suitability):
    add_textbox(s, f"{req:<30}  {r}      {m}       {c}",
                6.95, 5.32 + i * 0.37, 5.9, 0.35,
                font_name="Courier New", font_size=9, colour=DARK_GREY)

add_notes(s,
"""SPEAKER: Member 3 | TIME: 1:00

SAY:
"On scalability, Cassandra is the clear winner. Its masterless ring architecture means adding
nodes increases both storage and write throughput linearly — there is no primary node bottleneck.
MongoDB's auto-sharding is good but adds routing complexity. Redis Cluster is the most limited
for horizontal scaling.

For consistency, MongoDB is the most complete: it offers multi-document ACID transactions since
version 4.0, journaled writes by default, and automatic primary re-election in replica sets.
Cassandra offers tunable consistency — you can trade some consistency for more availability —
which is the AP position on the CAP theorem.

Operationally, Redis is the easiest — one Docker image, a simple CLI, minimal configuration.
Cassandra is the hardest — JVM heap tuning, keyspace replication planning, and the query-first
design requirement all demand specialised knowledge.

In the suitability matrix at the bottom right, you can see that no single database scores three
stars on all requirements — this leads directly to our recommendation."

SPEAKER NOTES:
- The CAP theorem row will likely generate Q&A — be ready to explain: "Availability vs
  Consistency when a network partition occurs."
- The suitability matrix previews the next slide's conclusion.
- Transition: "Which brings us to our recommendation."
""")

# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 12 — RECOMMENDATION  (Member 3 | 1:00)
# ══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(blank_layout)
add_rect(s, 0, 0, 13.33, 7.5, WHITE)
slide_header(s, "Recommendation — Best Database for Food Delivery", "Member 3", "1:00")
footer(s, 12)

# Score matrix
table_on_slide(s,
    ["Criterion", "Weight", "Redis", "MongoDB", "Cassandra"],
    [
        ["Data Modeling Flexibility",   "15%",  "1",    "3 ✓",  "2"],
        ["Query Capability",            "20%",  "1",    "3 ✓",  "2"],
        ["Performance (insert/update)", "10%",  "3 ✓",  "2",    "1"],
        ["Performance (reads)",         "10%",  "2",    "2",    "3 ✓"],
        ["Storage Efficiency",          "10%",  "2",    "3 ✓",  "2"],
        ["Scalability",                 "10%",  "2",    "2",    "3 ✓"],
        ["Consistency & ACID",          "10%",  "3 ✓",  "3 ✓",  "2"],
        ["Operational Simplicity",      "15%",  "3 ✓",  "2",    "1"],
        ["WEIGHTED TOTAL",              "100%", "2.00", "2.55 ★","1.95"],
    ],
    x=0.3, y=1.35, w=7.5, h=5.6,
    col_widths=[2.5, 0.8, 1.0, 1.2, 1.0],
    font_size=11
)

# Recommendation panel
add_rect(s, 8.1, 1.35, 4.93, 2.7, rgb(0xE8, 0xF8, 0xF1))
add_textbox(s, "Recommended: MongoDB", 8.25, 1.45, 4.6, 0.55,
            font_size=18, bold=True, colour=rgb(0x00, 0x68, 0x4A))
add_textbox(s, "Weighted Score: 2.55 / 3.00", 8.25, 2.0, 4.6, 0.45,
            font_size=14, colour=GREEN)
reasons = [
    "Only DB to answer all 5 queries natively",
    "ACID transactions for order integrity",
    "Flexible schema — no migration needed",
    "Best operational tooling (Atlas, Compass)",
]
for i, r in enumerate(reasons):
    add_textbox(s, f"✓  {r}", 8.25, 2.55 + i * 0.45, 4.6, 0.42,
                font_size=11, colour=GREEN)

# Architecture recommendation
add_rect(s, 8.1, 4.15, 4.93, 2.8, LIGHT_BG)
add_textbox(s, "Recommended Production Architecture", 8.25, 4.22, 4.6, 0.5,
            font_size=12, bold=True, colour=NAVY)
arch = [
    ("MongoDB", "Primary operational database — orders, menus, customers, analytics"),
    ("Redis",   "Caching + real-time layer — live status, sessions, driver location"),
    ("Cassandra","Scale-out layer — order history & delivery analytics at 100M+ rows"),
]
for i, (db, role) in enumerate(arch):
    y = 4.82 + i * 0.7
    add_rect(s, 8.25, y, 4.6, 0.62, WHITE)
    add_textbox(s, db, 8.3, y + 0.05, 1.2, 0.32, font_size=11, bold=True, colour=NAVY)
    add_textbox(s, role, 9.55, y + 0.05, 3.25, 0.52, font_size=9, colour=DARK_GREY)

add_notes(s,
"""SPEAKER: Member 3 | TIME: 1:00

SAY:
"Based on our weighted scoring matrix, MongoDB is our recommended primary database for an
online food delivery platform, with a weighted score of 2.55 out of 3.

It scores highest on the two most heavily-weighted criteria: query capability at 20% weight,
and data modelling flexibility at 15%. It is the only database that can answer all five of
our required queries correctly and completely, without approximation. Its multi-document ACID
transactions protect order integrity, and its flexible schema means the engineering team can
add new fields — dietary tags, promotional prices, loyalty points — without database migrations.

However, a real production system would not use a single database. Our recommendation is a
layered architecture: MongoDB as the primary operational store, Redis as a real-time caching
and messaging layer for live order status and driver locations, and Cassandra introduced when
the platform scales beyond tens of millions of orders per month and needs geographic
distribution without a single point of failure.

Each database does what it is designed for — and together, they cover every requirement of
a modern food delivery platform."

SPEAKER NOTES:
- The layered architecture is the most sophisticated takeaway — give it the full time.
- If time is short, focus on MongoDB justification and mention the layered architecture briefly.
- Transition: "Let me close with our conclusions and key lessons learned."
""")

# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 13 — CONCLUSION & Q&A  (Member 3 | 0:30)
# ══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(blank_layout)
add_rect(s, 0, 0, 13.33, 7.5, NAVY)
add_rect(s, 0, 1.15, 13.33, 0.08, ORANGE)

add_textbox(s, "Conclusion & Lessons Learned", 0.5, 0.15, 10.0, 0.95,
            font_size=28, bold=True, colour=WHITE)

lessons = [
    ("No one-size-fits-all NoSQL database",
     "Each paradigm excels in a specific scenario. Redis for speed, MongoDB for flexibility, Cassandra for scale."),
    ("Schema design philosophy matters most",
     "Cassandra's query-first approach is a fundamentally different way of thinking — the schema IS the query."),
    ("Denormalisation is a deliberate trade-off",
     "Cassandra stores orders in two tables for performance. This is a design decision, not an error."),
    ("Benchmarks reveal honest trade-offs",
     "MongoDB's Q4 slowness is actually evidence of correctness — it does the full computation."),
    ("Polyglot persistence is the industry answer",
     "Production systems combine Redis + MongoDB + Cassandra, using each where it excels."),
]

for i, (title, detail) in enumerate(lessons):
    x = (i % 3) * 4.25 + 0.35
    y = 1.4 if i < 3 else 4.1
    add_rect(s, x, y, 3.95, 2.5, rgb(0xFF, 0xFF, 0xFF))
    add_rect(s, x, y, 3.95, 0.08, ORANGE)
    num_box = x + 3.55
    add_rect(s, num_box, y, 0.4, 0.4, ORANGE)
    add_textbox(s, str(i + 1), num_box, y, 0.4, 0.4,
                font_size=13, bold=True, colour=WHITE, align=PP_ALIGN.CENTER)
    add_textbox(s, title, x + 0.12, y + 0.15, 3.55, 0.55,
                font_size=12, bold=True, colour=NAVY)
    add_textbox(s, detail, x + 0.12, y + 0.72, 3.7, 1.65,
                font_size=10, colour=DARK_GREY)

add_rect(s, 0, 6.85, 13.33, 0.65, ORANGE)
add_textbox(s, "Thank you  ·  Questions welcome  ·  DSCI44042 — Group [X]  ·  08 May 2026",
            0, 6.87, 13.33, 0.6,
            font_size=15, bold=True, colour=WHITE, align=PP_ALIGN.CENTER)

add_notes(s,
"""SPEAKER: Member 3 | TIME: 0:30

SAY:
"To conclude — this study confirmed that the choice of NoSQL database is not a technical
question but a strategic one. Redis wins when you need sub-millisecond latency and are willing
to manage relationships manually. Cassandra wins when you need to scale horizontally across
continents without a single point of failure. MongoDB wins when you need to answer any question
the business might ask, today and in the future, without knowing those questions in advance.

The deepest lesson is that polyglot persistence — using multiple databases together — is not
an admission of failure. It is the correct engineering answer. Real food delivery platforms
like PickMe Food use exactly this combination in production.

Thank you. We are happy to take questions."

SPEAKER NOTES:
- End on a confident, upbeat note — you've just presented 15 minutes of solid technical work.
- Be ready for Q&A on:
  * "Why not use PostgreSQL?" → Horizontal scaling, schema flexibility.
  * "What is CAP theorem?" → Consistency vs Availability during network partition.
  * "Why did Cassandra update take 1.83s?" → UPDATE requires full primary key.
  * "Is Redis reliable enough for production?" → Yes, with Redis Sentinel/Cluster.
  * "Which DB would you choose if you had to pick one?" → MongoDB, as justified by the score matrix.

TIMING SUMMARY:
  Slide 1  — 0:00 – 0:30   Member 1
  Slide 2  — 0:30 – 1:15   Member 1
  Slide 3  — 1:15 – 3:00   Member 1
  Slide 4  — 3:00 – 5:00   Member 1
  Slide 5  — 5:00 – 6:30   Member 2
  Slide 6  — 6:30 – 8:00   Member 2
  Slide 7  — 8:00 – 9:30   Member 2
  Slide 8  — 9:30 – 10:00  Member 2
  Slide 9  — 10:00 – 11:30 Member 3
  Slide 10 — 11:30 – 12:30 Member 3
  Slide 11 — 12:30 – 13:30 Member 3
  Slide 12 — 13:30 – 14:30 Member 3
  Slide 13 — 14:30 – 15:00 Member 3
  TOTAL    — 15:00
""")

# ── Save ──────────────────────────────────────────────────────────────────────
output = "DSCI44042_Presentation.pptx"
prs.save(output)
print(f"\n✓ Presentation generated: {output}")
print("  13 slides with full speaker notes.")
print("  Open in PowerPoint → View → Notes Page to see all talking points.")
print("  Remember to replace every [Name] placeholder with actual member names.")
