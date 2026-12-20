"""Versioned fictional corpus; source families are independently authored."""
import hashlib
import re
from collections import defaultdict

VERSION = "meridian-classification-v1"
# Each line is a separate source family. No label or file name is passed as a feature.
FAMILIES = {
    "hr_policy": [
        "Employees accrue paid annual leave each month. Managers approve vacation requests through the personnel portal before departure.",
        "Staff working remotely must communicate availability during core hours. Supervisors review flexible work arrangements every quarter.",
        "New hires receive probation feedback after thirty days. Human resources documents performance and handles extensions.",
        "Parental leave eligibility depends on length of employment. The benefits team administers return-to-work arrangements.",
        "Workers requesting sick leave should notify their line manager and provide medical certification for extended absences.",
        "Employee travel reimbursement covers approved fares and accommodation. Personnel must submit expense receipts within the payroll cycle.",
    ],
    "financial_report": [
        "Quarterly revenue increased while operating expenses declined. Gross profit and operating margin improved compared with the prior fiscal period.",
        "The balance sheet records current assets, liabilities and equity. Working capital rose following collection of receivables.",
        "Cash flow from financing included repayment of borrowings and dividends. Capital expenditure reduced investing cash flows.",
        "Management reviewed budget variance across cost centres. Forecast earnings reflect increased depreciation and reduced interest expense.",
        "Consolidated turnover and net income were higher year on year. The board reviewed profitability and liquidity ratios.",
        "The accounting close reconciled revenue recognition and accrued expenses. The interim statement reports EBITDA and cash reserves.",
    ],
    "invoice": [
        "Bill to the accounts payable contact. Quantity, unit price and tax are itemized; payment is due against the total amount outstanding.",
        "Invoice reference and remittance instructions accompany the services rendered. Subtotal plus GST gives the amount payable.",
        "The seller requests settlement of the attached invoice. Please quote the billing reference when transferring funds.",
        "Payment terms: net thirty days. Line items list consulting hours, hourly charges and applicable sales tax.",
        "This billing statement lists delivered goods, taxable value and balance due. Remit payment to the beneficiary account.",
        "Charges for completed installation are itemized below. The customer must use the invoice number when paying the outstanding sum.",
    ],
    "procurement": [
        "The requesting department seeks quotations from three vendors. Buyers assess lead time, unit cost and purchase order approval.",
        "Requisition for replacement equipment requires competitive bidding. The sourcing committee evaluates supplier offers against specifications.",
        "Purchase authorization follows a budget check and tender evaluation. Award the order after technical and commercial review.",
        "Bidders must submit technical proposals and pricing schedules by the closing date. Procurement will issue a purchase order to the selected bidder.",
        "A purchase request lists quantities and delivery destinations. Compare vendor quotes before releasing the order.",
        "The purchasing team invites expressions of interest for consumables. Selection criteria include delivery capacity and bid price.",
    ],
    "supplier_agreement": [
        "The supplier shall deliver components in agreed batches. Rejected shipments must be replaced and delivery failures incur service credits.",
        "Vendor and purchaser agree minimum stock levels and replenishment schedules. Acceptance testing applies to every delivery.",
        "The manufacturer warrants supplied materials against defects. Supplier performance is assessed by quality and on-time deliveries.",
        "The supply arrangement sets volume commitments, shipment schedules and remedies for defective products.",
        "The vendor shall maintain spare parts availability and replace nonconforming goods at its own cost.",
        "Both parties agree delivery windows, inspection procedures and product warranty obligations for recurring supplies.",
    ],
    "legal_contract": [
        "The parties agree to mutual confidentiality and dispute resolution. Governing law and jurisdiction apply to interpretation and enforcement.",
        "The licensee receives limited intellectual property rights. Assignment, indemnification and termination require written notice.",
        "This instrument binds successors and permitted assigns. Severability preserves remaining provisions if a clause is unenforceable.",
        "The parties execute a settlement releasing specified claims. No admission of liability is made and disputes proceed to arbitration.",
        "The recipient may not disclose proprietary information. Injunctive relief and governing law apply after termination.",
        "Rights under this lease are subject to written consent, indemnity and notice provisions. Courts retain exclusive jurisdiction.",
    ],
    "cybersecurity_policy": [
        "Privileged accounts require multifactor authentication. Administrators must rotate credentials and review access permissions regularly.",
        "Systems must encrypt stored data and use approved transport security. Security personnel maintain vulnerability remediation timelines.",
        "The organization requires endpoint protection, network segmentation and least privilege. Exceptions require security approval.",
        "Information assets must be classified and protected. Patch critical vulnerabilities and retain authentication logs.",
        "All production hosts shall enforce access control and encryption. Security reviews cover firewall rules and privileged sessions.",
        "Personnel must use approved password managers and report suspicious messages. Devices require security updates and access restrictions.",
    ],
    "incident_report": [
        "At 09:20 monitoring detected abnormal login activity. Analysts isolated the affected endpoint, reset credentials and preserved event logs.",
        "The service outage began after a failed release. Responders rolled back the deployment and recorded impact and recovery timestamps.",
        "A phishing alert triggered investigation. The response team quarantined messages, identified affected users and documented containment.",
        "Unusual outbound traffic was observed overnight. Incident responders blocked the destination and collected forensic evidence.",
        "The database became unavailable during maintenance. The on-call team restored service and recorded the root cause and corrective actions.",
        "Staff reported unauthorized access to a workstation. Investigators contained the compromise and prepared a post-incident timeline.",
    ],
    "compliance_document": [
        "The auditor sampled access reviews against the control framework. Findings include evidence gaps and assigned remediation owners.",
        "Regulatory obligations require documented attestations. Compliance officers maintain a register and track overdue corrective actions.",
        "The assessment maps control objectives to supporting evidence. Nonconformities are reported with remediation deadlines.",
        "An independent review tested mandatory retention controls. Management accepted findings and scheduled a follow-up audit.",
        "The certification assessment records conformity against applicable standards. Evidence and corrective actions are retained for auditors.",
        "The compliance register maps statutory obligations to accountable owners. Exceptions require documented approval and periodic review.",
    ],
    "operational_report": [
        "Daily production throughput exceeded target. Machine downtime and rejected units were logged during the second shift.",
        "Warehouse picking accuracy and shipment turnaround improved. Supervisors tracked backlog and staffing levels.",
        "The maintenance team recorded equipment utilization and preventive servicing. Capacity constraints affected the weekly output.",
        "Fulfilment metrics show order processing time and dispatch backlog. The operations manager allocated additional shifts.",
        "The plant reported unplanned downtime and output by assembly line. Production supervisors adjusted the work schedule.",
        "Service desk throughput and average resolution time were reviewed. Staffing adjustments reduced the queue of open tickets.",
    ],
    "meeting_minutes": [
        "Attendees reviewed the agenda and approved the previous minutes. Action items were assigned with due dates before adjournment.",
        "The chair opened the discussion and recorded decisions. Members agreed to revisit unresolved items at the next meeting.",
        "Present: committee representatives. Apologies were noted. The secretary recorded motions, votes and follow-up actions.",
        "Discussion covered project milestones. A decision was made by consensus and the next session was scheduled.",
        "The meeting opened with a review of outstanding actions. Participants agreed owners for new tasks and confirmed the next agenda.",
        "Minutes of the steering session record attendees, decisions, deferred topics and action owners. The chair closed the session.",
    ],
    "other_unknown": [
        "Welcome to the campus garden. Visitors can explore seasonal flowers and enjoy the shaded walking path.",
        "The cafeteria menu features lentil soup, sandwiches and fruit. Vegetarian options are available at the counter.",
        "A collection of photographs depicts local landmarks and landscapes. Prints are displayed in the reception gallery.",
        "The community newsletter announces a weekend chess tournament and a book exchange.",
        "A short guide describes the museum exhibits and opening hours. Visitors can collect a map at reception.",
        "The recreation club offers music practice sessions and hiking excursions. Members can borrow equipment from the clubhouse.",
    ],
}
SPLITS = ("train", "train", "train", "validation", "test", "test")

def dataset():
    rows = []
    for label, families in FAMILIES.items():
        for i, body in enumerate(families):
            group = hashlib.sha256(f"{label}:{i}".encode()).hexdigest()[:12]
            for j, wrapper in enumerate((
                "Meridian Dynamics Group\n{body}",
                "Reference {ref}\n{body}\nPrepared for internal circulation.",
                "Internal correspondence\n{body}\nQuestions may be directed to the responsible team.",
                "{body}\nRecord {ref} | Meridian Dynamics Group",
            )):
                ref = hashlib.sha256(f"{group}:{j}".encode()).hexdigest()[:8]
                rows.append(dict(dataset_version=VERSION, document_id=ref, label=label,
                    source_family=group, split=SPLITS[i], generation_method="authored family with deterministic layout variation",
                    review_status="synthetic authored; not independently reviewed", text=wrapper.format(body=body, ref=ref)))
    return rows

def assert_split_integrity(rows):
    groups = defaultdict(set)
    for r in rows:
        groups[r["source_family"]].add(r["split"])
    assert all(len(v) == 1 for v in groups.values())
    assert len({r["document_id"] for r in rows}) == len(rows)
    # Compare representative text from all families across split boundaries.
    def shingles(s):
        w = re.findall(r"[a-z]+", s.lower())
        return set(zip(w, w[1:], w[2:]))
    reps = [(r, shingles(r["text"])) for r in rows if r["text"].startswith("Meridian Dynamics Group\n")]
    for i, (a, x) in enumerate(reps):
        for b, y in reps[i+1:]:
            if a["split"] != b["split"]:
                assert len(x & y) / max(1, len(x | y)) < .65, (a["document_id"], b["document_id"])
