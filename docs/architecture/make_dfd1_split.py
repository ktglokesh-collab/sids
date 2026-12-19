from pathlib import Path
from xml.sax.saxutils import escape
import cairosvg

def render_svg(path, png, title, subtitle, W, H, nodes, edges, notes=None):
    p=[f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
    <defs><marker id="arr" markerWidth="11" markerHeight="11" refX="9" refY="5.5" orient="auto"><path d="M0,0 L11,5.5 L0,11 z" fill="#536A7E"/></marker><marker id="arrStart" markerWidth="11" markerHeight="11" refX="2" refY="5.5" orient="auto"><path d="M11,0 L0,5.5 L11,11 z" fill="#536A7E"/></marker></defs>
    <rect width="100%" height="100%" fill="white"/>
    <style>
    .title{{font:700 29px Arial,sans-serif;fill:#183B56}} .subtitle{{font:18px Arial,sans-serif;fill:#4A6378}}
    .t{{font:700 20px Arial,sans-serif;fill:#18354F}} .s{{font:16px Arial,sans-serif;fill:#3E5A70}}
    .et{{font:700 19px Arial,sans-serif;fill:#18354F}} .flow{{font:15px Arial,sans-serif;fill:#34495E;paint-order:stroke;stroke:white;stroke-width:5px;stroke-linejoin:round}}
    .note{{font:15px Arial,sans-serif;fill:#425B70}}
    </style>
    <text x="{W/2}" y="36" text-anchor="middle" class="title">{escape(title)}</text>
    <text x="{W/2}" y="65" text-anchor="middle" class="subtitle">{escape(subtitle)}</text>
    ''']
    palette={'customer':('#E8F1FC','#49637B'),'process':('#EAF2FB','#49637B'),'policy':('#FFF1D9','#B77C2C'),'human':('#E5F5EA','#438A60'),'ai':('#F4EDFF','#7956A5'),'system':('#EFF7E9','#66805C'),'store':('#F5F8FC','#667F95'),'qa':('#E8F1FC','#49637B'),'incident':('#F2EAFE','#7956A5')}
    for n in nodes:
        x,y,w,h,kind,head,sub=n
        fill,stroke=palette[kind]
        if kind=='store':
            p.append(f'<path d="M{x},{y+14} C{x},{y-3} {x+w},{y-3} {x+w},{y+14} L{x+w},{y+h-14} C{x+w},{y+h+3} {x},{y+h+3} {x},{y+h-14} Z" fill="{fill}" stroke="{stroke}" stroke-width="2.5"/>')
            p.append(f'<path d="M{x},{y+14} C{x},{y+31} {x+w},{y+31} {x+w},{y+14}" fill="none" stroke="{stroke}" stroke-width="2"/>')
        else:
            p.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" fill="{fill}" stroke="{stroke}" stroke-width="2.5"/>')
        hlines=head.split('|') if head else []
        for j,hl in enumerate(hlines):
            p.append(f'<text x="{x+w/2}" y="{y+36+j*23}" text-anchor="middle" class="t">{escape(hl)}</text>')
        lines=sub.split('|') if sub else []
        sub_start=y+(68 if len(hlines)<2 else 82)
        for j,line in enumerate(lines):
            p.append(f'<text x="{x+w/2}" y="{sub_start+j*19}" text-anchor="middle" class="s">{escape(line)}</text>')
    for e in edges:
        d,label,lx,ly,style=e
        dash=' stroke-dasharray="9 7"' if style=='dash' else ''
        p.append(f'<path d="{d}" fill="none" stroke="#536A7E" stroke-width="2.5" marker-end="url(#arr)"{dash}/>')
        if label:
            p.append(f'<text x="{lx}" y="{ly}" text-anchor="middle" class="flow">{escape(label)}</text>')
    if notes:
        for x,y,txt in notes:
            p.append(f'<text x="{x}" y="{y}" text-anchor="middle" class="note">{escape(txt)}</text>')
    p.append('</svg>')
    svg=''.join(p)
    Path(path).write_text(svg,encoding='utf-8')
    cairosvg.svg2png(bytestring=svg.encode(),write_to=png,output_width=W,output_height=H)

# Diagram A: individual complaint and resolution flow
W,H=1600,650
nodes=[
 (45,230,190,140,'customer','Customer','App · web · phone'),
 (285,230,220,140,'process','P1 Intake & validate','Schema · duplicates|Attachment safety'),
 (555,230,220,140,'process','P2 Understand','Language · category|Urgency · evidence'),
 (825,230,220,140,'process','P3 Resolve context','Customer · order · line|Delivery · batch · route'),
 (1095,230,220,140,'policy','P4 Policy & risk','Effective rules · evidence|Eligibility · authority'),
 (1365,230,200,140,'human','P5 Human decision','Agent review · approve|Edit · reject · escalate'),
 (555,75,220,105,'ai','AI gateway','Text · vision · OCR|Minimised inputs'),
 (825,75,220,105,'system','Source systems','Commerce · delivery/POD|QA / batch records'),
 (1365,75,200,105,'customer','Support agent','Assigned queue|Role-scoped approval'),
 (285,465,220,105,'store','D1 Case store','Original text · attachments|Interaction history'),
 (825,465,220,105,'store','D2 Context cache','Verified IDs · timestamps|Source freshness'),
 (1095,465,220,105,'store','D3 Policy registry','Signed versions · effective dates|Clause and rule provenance'),
 (1365,465,200,120,'store','D4 Decision|ledger','Recommendation · approver|Action · audit trail'),
]
edges=[
 ('M235,300 L285,300','',260,282,''),
 ('M505,300 L555,300','',530,282,''),
 ('M775,300 L825,300','',800,282,''),
 ('M1045,300 L1095,300','',1070,282,''),
 ('M1315,300 L1365,300','',1340,282,''),
 ('M665,180 L665,230','',760,205,''),
 ('M935,180 L935,230','',1000,205,''),
 ('M1465,180 L1465,230','',1530,205,''),
 ('M395,370 L395,465','',440,420,''),
 ('M935,370 L935,465','',1000,420,''),
 ('M1205,465 L1205,410 L1205,370','',1260,425,''),
 ('M1465,370 L1465,465','',1520,420,''),
 ('M1465,370 L1465,405 L140,405 L140,370','',790,395,'dash'),
]
render_svg('/mnt/data/resolveiq_work/dfd_level1a_case.svg','/mnt/data/resolveiq_work/dfd_level1a_case.png','DFD Level 1A — Individual complaint resolution','Customer intake → evidence understanding → verified context → policy evaluation → human-authorised resolution',W,H,nodes,edges)

# Diagram B: cross-case signal, investigation and corrective action
W,H=1600,600
nodes=[
 (55,190,250,150,'store','D1 Complaint cases','Unique cases · category|Dates · source references'),
 (55,395,250,130,'store','D2 Exposure context','Eligible deliveries / units|Batch · route · rider links'),
 (400,255,290,170,'human','P6 Signal detection','Normalized rate · baseline|Minimum sample · uncertainty'),
 (800,255,250,170,'qa','Operations / QA','Triage · corroborate|Assign accountable owner'),
 (1160,255,270,170,'incident','P7 Investigation / CAPA','RCA · containment · action|Effectiveness verification'),
 (1160,465,270,95,'store','D5 Incident / action store','Signal · owner · status · evidence'),
 (800,465,250,120,'store','D4 Decision / audit|ledger','Human disposition · timestamps'),
]
edges=[
 ('M305,260 L400,320','',352,245,''),
 ('M305,460 L350,460 L350,380 L400,380','',375,445,''),
 ('M690,340 L800,340','',745,320,''),
 ('M1050,340 L1160,340','',1105,320,''),
 ('M1295,425 L1295,465','',1430,450,''),
 ('M925,425 L925,465','',1000,450,''),
 ('M1295,465 L1295,445 L925,445 L925,425','',1110,438,'dash'),
]
notes=[(800,150,'Signals are investigation candidates, not root-cause or personnel-blame findings.')]
render_svg('/mnt/data/resolveiq_work/dfd_level1b_incident.svg','/mnt/data/resolveiq_work/dfd_level1b_incident.png','DFD Level 1B — Cross-case incident intelligence and corrective action','Complaint evidence is aggregated across batches, routes and riders, then investigated and verified by accountable humans',W,H,nodes,edges,notes)
print('Created split DFD Level 1 diagrams')
