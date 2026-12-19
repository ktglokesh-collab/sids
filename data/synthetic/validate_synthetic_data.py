#!/usr/bin/env python3
"""Validate ResolveIQ synthetic PS2 benchmark integrity and leakage boundaries."""
from pathlib import Path
import csv, json, sys

ROOT = Path(__file__).resolve().parent

def read(rel):
    with (ROOT / rel).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def unique(rows, key, label):
    vals=[r[key] for r in rows]
    assert len(vals)==len(set(vals)), f"Duplicate {label} values in {key}"
    return set(vals)

tickets=read('tickets.csv')
gt=read('evaluation/ticket_ground_truth.csv')
inputs=read('inference_input.csv')
classifier=read('classifier_payload.csv')
contexts=read('demo_context_lookup_responses.csv')
customers=read('customers.csv'); orders=read('orders.csv'); deliveries=read('deliveries.csv')
batches=read('batches.csv'); routes=read('routes.csv'); riders=read('riders.csv')
attachments=read('attachments_manifest.csv')

assert len(tickets)==400
assert len({r['case_id'] for r in tickets})==360
assert sum(r['is_repeat_contact'].lower()=='true' for r in tickets)==40
assert len(gt)==len(inputs)==len(classifier)==len(contexts)==400
assert len(customers)==213 and len(orders)==360 and len(deliveries)==360

ids={
 'tickets':unique(tickets,'ticket_id','ticket IDs'),
 'cases':{r['case_id'] for r in tickets},
 'customers':unique(customers,'customer_id','customer IDs'),
 'orders':unique(orders,'order_id','order IDs'),
 'deliveries':unique(deliveries,'delivery_id','delivery IDs'),
 'batches':unique(batches,'batch_id','batch IDs'),
 'routes':unique(routes,'route_id','route IDs'),
 'riders':unique(riders,'rider_id','rider IDs'),
 'attachments':unique(attachments,'attachment_id','attachment IDs'),
}
for r in tickets:
    assert r['customer_id'] in ids['customers']
    for field, bucket in [('order_id','orders'),('delivery_id','deliveries'),('batch_id','batches'),('route_id','routes'),('rider_id','riders')]:
        if r.get(field): assert r[field] in ids[bucket], f"Unknown {field}={r[field]}"
    if r.get('attachment_id'): assert r['attachment_id'] in ids['attachments']

# Ground-truth and classifier correlation keys must align without sharing labels.
assert {r['ticket_id'] for r in gt} == ids['tickets']
assert {r['ticket_id'] for r in classifier} == ids['tickets']
assert {r['ticket_id'] for r in contexts} == ids['tickets']
assert set(classifier[0]) == {'ticket_id','complaint_text','has_attachment'}
assert 'expected_category' not in classifier[0] and 'batch_id' not in classifier[0]

# Repeat contacts stay with their underlying case in one split.
case_splits={}
for r in gt:
    case_splits.setdefault(r['case_id'],set()).add(r['group_split'])
assert all(len(s)==1 for s in case_splits.values())
assert len(read('evaluation/incident_ground_truth.csv'))==4
assert (ROOT/'evaluation/entity_exposure_metrics.csv').exists()
assert not (ROOT/'entity_exposure_metrics.csv').exists()

report={
 'status':'PASS', 'ticket_interactions':len(tickets), 'underlying_cases':len(ids['cases']),
 'repeat_contacts':40, 'customers':len(customers), 'orders':len(orders), 'deliveries':len(deliveries),
 'classifier_fields':list(classifier[0].keys()), 'repeat_split_consistency':True,
 'fk_checks':'PASS', 'image_pixels_included':False,
 'note':'All data synthetic; see DATA_CARD.md for limitations and permitted claims.'
}
print(json.dumps(report,indent=2))
