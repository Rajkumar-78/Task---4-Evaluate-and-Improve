#!/usr/bin/env python3
"""Generate a synthetic 52-file company corpus (20 PDF + 18 DOCX + 14 CSV) for
the fictional company 'Northwind Dynamics' and write sources.md.

All content is original/synthetic, so there are no licensing issues.
Deterministic (seeded) so re-running produces identical files.
"""
import csv, random, sys
from pathlib import Path

from docx import Document
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "corpus"
random.seed(42)

# --------------------------------------------------------------------- PDFs
# slug -> (title, owner, [(heading, text)])   one section per PDF page
PDFS = {
"leave_policy": ("Leave Policy", "HR", [
 ("1. Annual Leave", "Every full-time employee receives 24 days of paid annual leave per calendar year. Up to 5 unused days may be carried over and must be used by March 31 of the following year; anything above 5 days is forfeited. Part-time staff accrue leave pro rata."),
 ("2. Sick Leave", "Employees receive 12 days of paid sick leave per year. A medical certificate is required after 2 consecutive sick days. Sick leave does not carry over."),
 ("3. Parental Leave", "The primary caregiver receives 26 weeks of fully paid parental leave and the secondary caregiver receives 12 weeks. Leave may be taken within 12 months of the birth or adoption and can be split into two blocks."),
 ("4. Requesting Leave and Bereavement", "Leave of 5 or more working days must be requested in PeopleHub at least 14 days in advance and is approved by the line manager within 3 business days. Bereavement leave is 5 days for immediate family and 3 days for extended family."),
]),
"remote_work_policy": ("Remote and Hybrid Work Policy", "HR", [
 ("1. Hybrid Model", "Northwind follows a hybrid model: 3 days per week in the office and 2 days remote. Teams agree anchor days so that colleagues overlap. Core collaboration hours are 10:00 to 16:00 local time."),
 ("2. Home Office Support", "New remote-eligible employees receive a one-time home office stipend of $600 and a monthly internet allowance of $40. Furniture bought with the stipend remains company property for 12 months."),
 ("3. Working From Abroad", "Employees may work from another country for up to 20 days per calendar year with written approval from their manager and the Tax team. Longer periods are not permitted because of tax and permanent-establishment risk."),
 ("4. Equipment Return", "Laptops, monitors and badges must be returned within 10 business days after the last working day. Unreturned equipment is deducted at depreciated value where local law allows."),
]),
"expense_policy": ("Expense Reimbursement Policy", "Finance", [
 ("1. Allowable Expenses", "Meals are reimbursed up to $60 per day domestically and $85 per day internationally. Alcohol is not reimbursable unless it is part of a pre-approved client event. Mileage is reimbursed at $0.67 per mile."),
 ("2. Receipts and Deadlines", "Receipts are mandatory for every expense above $25. Claims must be submitted within 30 days of the expense date through the ExpenseDesk tool. Approved claims are paid within 10 business days."),
 ("3. Approval Thresholds", "Managers approve expenses up to $1,000, directors approve up to $5,000 and a vice president must approve anything above $5,000. Employees can never approve their own expenses."),
]),
"travel_policy": ("Business Travel Policy", "Finance", [
 ("1. Booking Rules", "All travel must be booked through the Voyager portal at least 14 days in advance. Economy class is required for flights under 6 hours; premium economy is allowed for flights of 6 hours or longer. Business class requires VP approval."),
 ("2. Accommodation", "The hotel cap is $220 per night in major cities (New York, London, San Francisco, Singapore, Sydney) and $160 per night elsewhere. Extended stays beyond 14 nights should use serviced apartments."),
 ("3. Ground Transport and Insurance", "Rental cars must be mid-size or smaller. All trips are covered by Globex Assist travel insurance. The 24/7 travel emergency hotline is +1-555-0142."),
]),
"code_of_conduct": ("Code of Conduct", "Legal", [
 ("1. Our Principles", "We act with integrity, respect colleagues and customers, and comply with the law. Every employee must complete the annual Code of Conduct training by November 30."),
 ("2. Gifts and Conflicts of Interest", "Gifts from vendors or customers may not exceed $100 in value per year and must be declared. Any potential conflict of interest must be disclosed to the line manager and Compliance within 10 days."),
 ("3. Speaking Up", "Concerns can be raised with a manager, HR, or the independent Ethics Hotline at 1-800-555-0199, available 24/7. Northwind prohibits retaliation against anyone who raises a concern in good faith."),
]),
"data_privacy_policy": ("Data Privacy Policy", "Legal", [
 ("1. Principles", "Northwind processes personal data in line with GDPR and applicable local laws. We collect only what is necessary, for a stated purpose, and we document the legal basis for every processing activity."),
 ("2. Data Subject Requests", "Requests for access, correction or deletion must be answered within 30 days. Requests are logged in the PrivacyLog tool and routed to the Data Protection Officer at dpo@northwind.example."),
 ("3. Breach Notification", "Any suspected personal data breach must be reported to the Data Protection Officer within 24 hours of discovery. The company notifies the supervisory authority within 72 hours where required."),
 ("4. Retention", "Customer contract data is retained for 7 years after contract end. Application and access logs are retained for 13 months. Recruitment data of unsuccessful candidates is deleted after 12 months."),
]),
"information_security_policy": ("Information Security Policy", "Security", [
 ("1. Authentication", "Multi-factor authentication (MFA) is mandatory for all corporate systems. Administrators must use hardware security keys. SSO through the Northwind identity provider is required for all SaaS tools."),
 ("2. Endpoint Protection", "All laptops use full-disk encryption and the managed endpoint agent. USB mass storage is blocked by default; exceptions need approval from the Security team."),
 ("3. Patching", "Critical vulnerabilities must be patched within 7 days, high severity within 30 days and medium severity within 90 days. Emergency patches follow the change-management fast track."),
 ("4. Reporting", "Suspected phishing must be reported with the Report Phish button or to security@northwind.example. An external penetration test is performed once per year."),
]),
"incident_response_plan": ("Incident Response Plan", "Security", [
 ("1. Severity Levels", "Incidents are classified SEV1 (critical outage or data breach), SEV2 (major degradation), SEV3 (minor impact) and SEV4 (no customer impact). The on-call engineer assigns the initial severity."),
 ("2. Response Targets", "For SEV1 the response must begin within 15 minutes and status updates are posted every 30 minutes. SEV2 requires a response within 1 hour with updates every 2 hours."),
 ("3. Roles", "Each SEV1 and SEV2 incident has an Incident Commander, a Communications Lead and a Scribe. Paging is performed through the OnCallBridge tool."),
 ("4. Postmortem", "A blameless postmortem must be published within 5 business days of a SEV1 or SEV2 incident. Action items are tracked in the reliability backlog and reviewed monthly."),
]),
"onboarding_guide": ("Employee Onboarding Guide", "HR", [
 ("1. First Day", "New hires collect their laptop at 9:30 on the first day from the IT desk. Each hire is assigned an onboarding buddy for the first 90 days."),
 ("2. First Two Weeks", "Mandatory training (Security Awareness, Code of Conduct, Data Privacy) must be completed within the first 14 days. Benefits enrollment must be completed within 30 days of the start date."),
 ("3. Probation and Check-ins", "The probation period is 6 months. Managers hold 30-60-90 day check-ins and document goals in PeopleHub."),
]),
"performance_review_policy": ("Performance Review Policy", "HR", [
 ("1. Review Cycle", "Performance reviews take place twice a year, in June (mid-year) and December (annual). Ratings use a 1 to 5 scale where 3 means meets expectations."),
 ("2. Feedback", "Each annual review includes 360 feedback from at least 4 reviewers chosen by the employee and manager. Calibration sessions are held by each department before ratings are final."),
 ("3. Promotions", "Promotion cycles run in April and October. A promotion requires two consecutive ratings of 4 or higher or a documented sustained impact case."),
 ("4. Performance Improvement Plans", "An employee rated 1 or 2 may be placed on a Performance Improvement Plan (PIP) lasting 60 days with fortnightly check-ins."),
]),
"procurement_policy": ("Procurement Policy", "Finance", [
 ("1. Purchase Orders", "A purchase order (PO) must be approved before any purchase above $1,000. Invoices without a PO are returned to the requester."),
 ("2. Competitive Quotes", "Purchases above $10,000 require three written quotes. Purchases above $50,000 additionally need Legal review and CFO approval."),
 ("3. Payment Terms", "Standard supplier payment terms are net 45 days. Early-payment discounts must be approved by the Treasury team. Preferred vendors are listed in the vendor register."),
]),
"benefits_summary": ("Employee Benefits Summary", "HR", [
 ("1. Health and Wellbeing", "Northwind pays 85% of health insurance premiums for employees and 70% for dependents. A wellness stipend of $50 per month is available for gym or mental-health apps."),
 ("2. Retirement and Equity", "The company matches 401(k) contributions up to 5% of salary with immediate vesting. The Employee Stock Purchase Plan gives a 15% discount on shares."),
 ("3. Learning", "Each employee has a learning budget of $1,500 per year for courses, books and conferences, approved by the manager."),
]),
"whistleblower_policy": ("Whistleblower Policy", "Legal", [
 ("1. Scope", "This policy protects anyone reporting suspected fraud, corruption, safety violations or breaches of law. Reports may be made anonymously through the Ethics Hotline or the web portal."),
 ("2. Handling Reports", "Receipt is acknowledged within 5 business days and an initial assessment is completed within 10 business days. Serious cases are escalated to the Audit Committee of the Board."),
 ("3. Protection", "Retaliation is a disciplinary offence. Confidentiality of the reporter is protected except where disclosure is required by law."),
]),
"anti_harassment_policy": ("Anti-Harassment Policy", "HR", [
 ("1. Zero Tolerance", "Northwind has zero tolerance for harassment, bullying or discrimination, including in remote settings and at company events."),
 ("2. Complaint Process", "Complaints can be made to HR, any manager or the Ethics Hotline. HR acknowledges the complaint within 2 business days and aims to complete the investigation within 30 days."),
 ("3. Training", "All employees complete anti-harassment training every 12 months; people managers complete an additional 2-hour module."),
]),
"business_continuity_plan": ("Business Continuity and Disaster Recovery Plan", "IT", [
 ("1. Recovery Objectives", "Tier-1 systems have a Recovery Time Objective (RTO) of 4 hours and a Recovery Point Objective (RPO) of 15 minutes. Tier-2 systems have an RTO of 24 hours and an RPO of 4 hours."),
 ("2. Backups and Testing", "Backups are replicated to a second cloud region. Disaster recovery failover tests are run twice a year, in April and October."),
 ("3. Crisis Management", "The crisis management team is led by the Chief Operating Officer. Employees are notified through the Alertly mass-notification system and the emergency phone tree."),
]),
"password_and_access_standard": ("Password and Access Standard", "Security", [
 ("1. Password Rules", "Passwords must be at least 14 characters. Privileged account passwords must be rotated every 90 days; standard passwords are not rotated unless compromised. Password managers are provided to all staff."),
 ("2. Access Reviews", "Managers must review team access rights every quarter. Access for leavers must be removed within 24 hours of the termination date."),
 ("3. Shared Accounts", "Shared accounts are prohibited. Service accounts must have a named owner and their secrets must be stored in the approved vault."),
]),
"vendor_risk_management": ("Vendor Risk Management Standard", "Procurement", [
 ("1. Vendor Tiers", "Vendors are classified Tier 1 (critical or handling customer data), Tier 2 (important) or Tier 3 (low risk). Tier 1 vendors undergo a full security assessment every year."),
 ("2. Required Evidence", "Tier 1 vendors must provide a current SOC 2 Type II report or ISO 27001 certificate. Contracts must require breach notification within 48 hours."),
 ("3. Offboarding", "When a vendor is terminated, access is revoked within 5 business days and data is returned or destroyed with written confirmation."),
]),
"sustainability_policy": ("Sustainability Policy", "Operations", [
 ("1. Climate Targets", "Northwind aims to cut greenhouse gas emissions by 40% by 2027 compared with the 2022 baseline and to reach carbon neutrality by 2030."),
 ("2. Offices and Devices", "All offices must source renewable electricity where available. Retired devices are recycled through certified e-waste partners; at least 90% of retired devices must be reused or recycled."),
 ("3. Commuting", "Employees receive a commuter benefit of $120 per month for public transport or cycling."),
]),
"social_media_policy": ("Social Media Policy", "Communications", [
 ("1. Official Channels", "Only authorised spokespeople may speak on behalf of Northwind. Media enquiries must be forwarded to comms@northwind.example within 1 business day."),
 ("2. Personal Accounts", "Employees may mention their employer on personal accounts but must state that views are their own. Confidential information, unreleased products and customer data must never be posted."),
 ("3. Crisis Posts", "During an incident, only the Communications Lead publishes public statements. Employees should not speculate about causes."),
]),
"diversity_inclusion_charter": ("Diversity and Inclusion Charter", "HR", [
 ("1. Goals", "Northwind targets 40% women in leadership roles by 2028 and publishes progress annually. Inclusive hiring requires a diverse interview panel for every role at manager level and above."),
 ("2. Pay Equity", "An independent pay equity audit is conducted every year and gaps above 3% are corrected in the next compensation cycle."),
 ("3. Employee Resource Groups", "Each employee resource group (ERG) receives an annual budget of $5,000 and an executive sponsor."),
]),
}

# -------------------------------------------------------------------- DOCX
OFFICES = [
 ("austin_hq","Austin (Headquarters)","500 Congress Avenue, Austin, TX 78701, USA","08:00-19:00",6,420,"Free for badge holders in Garage B; 40 EV chargers","+1-555-0110","MetroRail Red Line, Congress Station"),
 ("london","London","12 Finsbury Square, London EC2A 1AS, UK","08:00-18:30",3,180,"No parking; cycle storage for 60 bikes","+44-20-5550-0120","Moorgate and Liverpool Street stations"),
 ("berlin","Berlin","Torstrasse 99, 10119 Berlin, Germany","08:30-18:00",2,120,"Limited: 15 spaces, book via Voyager","+49-30-5550-0130","U8 Rosenthaler Platz"),
 ("bengaluru","Bengaluru","Tower C, Outer Ring Road, Bellandur, Bengaluru 560103, India","08:00-20:00",4,350,"Basement parking for 120 cars and 200 two-wheelers","+91-80-5550-0140","Bellandur Road metro shuttle"),
 ("singapore","Singapore","18 Robinson Road, Singapore 048547","08:30-18:30",2,90,"No parking; nearby public car park","+65-5550-0150","Raffles Place MRT"),
 ("toronto","Toronto","200 King Street West, Toronto, ON M5H 3T4, Canada","08:00-18:00",2,110,"Paid parking at $18 per day, reimbursed for carpoolers","+1-416-555-0160","St Andrew subway station"),
 ("sydney","Sydney","1 Martin Place, Sydney NSW 2000, Australia","08:30-17:30",1,70,"No parking; bike racks","+61-2-5550-0170","Martin Place station"),
 ("dublin","Dublin","Grand Canal Dock, Dublin 2, Ireland","08:30-18:00",2,95,"20 spaces allocated by lottery","+353-1-555-0180","Docklands DART station"),
]

def office_doc(o):
    slug, city, addr, hours, floors, cap, parking, phone, transit = o
    wifi = f"NW-{slug.split('_')[0].upper()}-STAFF"
    return (f"Office Guide: {city}", [
     ("Overview", [f"The {city} office is located at {addr}. It occupies {floors} floor(s) and has a capacity of {cap} people.",
                   f"The nearest public transport is {transit}."]),
     ("Access and Hours", [f"The office is open {hours} on weekdays. Badge access works 24/7 for employees.",
                           "Visitors must be registered by their host at least 1 day ahead and must wear a visitor badge at all times."]),
     ("Facilities", [f"Parking: {parking}.", f"Staff Wi-Fi network: {wifi}; guests use NW-GUEST with a daily code from reception.",
                     "Each office has a wellness room, a quiet room and at least one bookable all-hands space."]),
     ("Emergency Contacts", [f"The security desk can be reached on {phone}. In an emergency always call local emergency services first, then notify the security desk."]),
    ])

DOCX = {
"product_atlas_gateway": ("Product Datasheet: Atlas Gateway AG-200", [
 ("Overview", ["The Atlas Gateway AG-200 is Northwind's flagship industrial edge gateway. It aggregates data from field devices and forwards it securely to Cirrus Cloud."]),
 ("Specifications", ["The AG-200 provides 8 x 10 GbE ports and a maximum throughput of 40 Gbps. Typical power consumption is 150 W.",
                     "Mean time between failures (MTBF) is 200,000 hours. The operating temperature range is 0 to 50 degrees Celsius."]),
 ("Commercial Terms", ["The list price is $4,200 per unit. The standard warranty is 3 years; an extended warranty of up to 5 years costs 12% of the list price per additional year."]),
]),
"product_beacon_sensor": ("Product Datasheet: Beacon Sensor BS-10", [
 ("Overview", ["The Beacon Sensor BS-10 is a wireless temperature and vibration sensor for industrial assets."]),
 ("Specifications", ["Battery life is 5 years with a user-replaceable cell. Radio range is up to 300 metres line of sight using LoRa.",
                     "The housing is rated IP67 and the operating temperature range is minus 30 to 70 degrees Celsius."]),
 ("Commercial Terms", ["The list price is $89 per sensor with volume discounts starting at 500 units. The warranty is 2 years."]),
]),
"product_cirrus_cloud": ("Product Datasheet: Cirrus Cloud Platform", [
 ("Overview", ["Cirrus Cloud is Northwind's SaaS analytics platform for device fleets, available in 6 regions worldwide."]),
 ("Plans", ["The Starter plan costs $49 per month and includes 5 users and 100 GB of storage. The Business plan costs $199 per month and includes 50 users and 2 TB of storage.",
            "The Enterprise plan is priced individually and includes single sign-on, a dedicated success manager and custom retention."]),
 ("Service Levels", ["Cirrus Cloud has an uptime SLA of 99.95% per month for Business and Enterprise plans. Starter is best effort at 99.5%.",
                     "SLA credits are 10% of the monthly fee for each 0.1% below the commitment, capped at 50%."]),
]),
"sop_customer_onboarding": ("SOP: Customer Onboarding", [
 ("Kickoff", ["A kickoff call must be held within 3 business days after contract signature. The customer success manager shares the onboarding plan at kickoff."]),
 ("Implementation", ["Standard implementation takes 14 days. Two training sessions of 90 minutes each are delivered to the customer's administrators."]),
 ("Go-Live Checklist", ["Before go-live confirm SSO is configured, data import is validated and the support contact list is complete. A 30-day health check is scheduled after go-live."]),
]),
"sop_software_release": ("SOP: Software Release", [
 ("Release Train", ["Northwind ships on a release train every 2 weeks on Tuesday at 10:00 UTC. Code freeze starts the Monday before at 18:00 UTC."]),
 ("Deployment Steps", ["Each release is first deployed as a canary to 5% of traffic for 1 hour. If error rate stays below 0.5% the rollout continues to 100%."]),
 ("Rollback", ["A rollback must be completed within 30 minutes of the decision. The release manager owns the go or no-go decision."]),
]),
"sop_backup_restore": ("SOP: Backup and Restore", [
 ("Schedule", ["Incremental backups run daily at 02:00 UTC and full backups run every Sunday. Backups are retained for 35 days."]),
 ("Restore Testing", ["A restore test is performed monthly on a random sample of 5 systems and results are logged in the compliance register."]),
 ("Restore Requests", ["A restore request must be fulfilled within 4 hours for Tier-1 systems. Requests are raised through the IT service desk."]),
]),
"minutes_q3_planning": ("Meeting Minutes: Q3 Planning Review", [
 ("Attendees and Purpose", ["Held on September 18, 2026 with the executive team to review Q3 results and agree the Q4 plan."]),
 ("Decisions", ["The R&D budget was increased by 12% for 2027. The Beacon BS-20 sensor will launch in Q1 2027.",
                "The company will hire 30 engineers in 2027 and add a second floor at the Bengaluru office."]),
 ("Action Items", ["Finance to publish the revised budget by October 15. Product to deliver the BS-20 launch plan by November 1."]),
]),
"minutes_security_review": ("Meeting Minutes: Quarterly Security Review", [
 ("Findings", ["The review on October 6, 2026 reported 14 high-severity vulnerabilities, all remediated within the 30-day target. The phishing simulation click rate was 3.1%, down from 5.4%."]),
 ("Decisions", ["Hardware security keys will be mandatory for all employees by January 31, 2027. USB exceptions will be reviewed quarterly."]),
 ("Action Items", ["IT to distribute 1,800 security keys by December 15. Security to run a tabletop SEV1 exercise in November."]),
]),
"engineering_handbook": ("Engineering Handbook", [
 ("Code Review", ["Every pull request needs 2 approvals, at least one from a code owner. Minimum automated test coverage is 80% for new code."]),
 ("Branching", ["Branches are named feature/<ticket>-<short-name> or fix/<ticket>-<short-name>. Main is protected and merges use squash commits."]),
 ("On-Call", ["On-call rotations last 1 week. On-call engineers receive $500 per week of compensation and a day off in lieu after a SEV1 night page."]),
]),
"support_playbook": ("Customer Support Playbook", [
 ("Response Targets", ["Priority 1 tickets must receive a first response within 15 minutes, 24/7. The CSAT target is 4.6 out of 5."]),
 ("Escalation", ["Tier 1 agents escalate to Tier 2 after 30 minutes without progress on P1 tickets. Tier 2 escalates to engineering through the OnCallBridge tool."]),
 ("Refunds", ["Support agents may approve refunds of up to $500 within 30 days of purchase. Larger refunds require the support manager."]),
]),
}

# --------------------------------------------------------------------- CSVs
def write_csv(name, header, rows):
    p = OUT / "csv" / f"{name}.csv"
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)

def make_csvs():
    write_csv("faq", ["id","category","question","answer"], [
     (1,"HR","How many vacation days do I get?","24 days of paid annual leave per year; up to 5 days can be carried over until March 31."),
     (2,"HR","When are performance reviews?","In June (mid-year) and December (annual)."),
     (3,"IT","How do I reset my password?","Use the self-service portal at id.northwind.example; MFA is required."),
     (4,"IT","How do I report a phishing email?","Click the Report Phish button or email security@northwind.example."),
     (5,"Finance","What is the daily meal limit when travelling abroad?","$85 per day for international travel."),
     (6,"Finance","How long do I have to submit an expense claim?","30 days from the expense date."),
     (7,"HR","Can I work from another country?","Yes, up to 20 days per year with manager and Tax approval."),
     (8,"IT","What is the VPN endpoint?","vpn.northwind.example; use the managed client with MFA."),
     (9,"Legal","Where can I report ethics concerns?","Call the Ethics Hotline at 1-800-555-0199 or use the web portal."),
     (10,"HR","How much is the learning budget?","$1,500 per employee per year."),
     (11,"Facilities","How do I book a meeting room?","Use the RoomBook app or the Outlook room finder."),
     (12,"IT","How long can a laptop refresh take?","Standard laptops are refreshed every 36 months; developer laptops every 30 months."),
     (13,"Support","What is the first response time for P1 tickets?","15 minutes, 24/7."),
     (14,"Sales","What is the maximum discount a sales rep can offer?","15%; discounts above 15% need director approval and above 25% need the CRO."),
     (15,"HR","How do I enrol in benefits?","Within 30 days of your start date in PeopleHub."),
     (16,"Finance","Who approves expenses above $5,000?","A vice president."),
     (17,"IT","Can I use a personal phone for work email?","Yes, if it is enrolled in mobile device management and has a screen lock."),
     (18,"Security","How often is the penetration test?","Once per year by an external firm."),
     (19,"HR","What is the notice period for resignation?","1 month for staff, 3 months for directors and above."),
     (20,"Facilities","What are the visitor rules?","Visitors must be registered 1 day ahead and wear a visitor badge."),
    ])
    write_csv("holidays_2026", ["date","holiday","applies_to"], [
     ("2026-01-01","New Year's Day","All offices"),("2026-01-26","Republic Day","Bengaluru"),("2026-02-16","Presidents' Day","Austin, Toronto"),
     ("2026-04-03","Good Friday","London, Berlin, Dublin, Sydney, Toronto"),("2026-05-01","Labour Day","Berlin, Bengaluru, Singapore"),
     ("2026-05-25","Memorial Day","Austin"),("2026-07-03","Independence Day (observed)","Austin"),("2026-08-15","Independence Day","Bengaluru"),
     ("2026-09-07","Labor Day","Austin, Toronto"),("2026-10-02","Gandhi Jayanti","Bengaluru"),("2026-11-26","Thanksgiving","Austin"),
     ("2026-12-24","Company shutdown day 1","All offices"),("2026-12-25","Christmas Day","All offices"),("2026-12-31","Company shutdown day 2","All offices"),
    ])
    write_csv("sla_matrix", ["plan","priority","first_response","resolution_target","support_hours"], [
     ("Starter","P1","4 hours","3 business days","Business hours"),("Starter","P2","1 business day","5 business days","Business hours"),
     ("Starter","P3","2 business days","10 business days","Business hours"),("Business","P1","1 hour","8 hours","24/7"),
     ("Business","P2","4 hours","2 business days","Business hours"),("Business","P3","1 business day","5 business days","Business hours"),
     ("Enterprise","P1","15 minutes","4 hours","24/7"),("Enterprise","P2","1 hour","1 business day","24/7"),
     ("Enterprise","P3","4 hours","3 business days","Business hours"),("Enterprise","P4","1 business day","10 business days","Business hours"),
    ])
    write_csv("glossary", ["term","definition"], [
     ("RTO","Recovery Time Objective: the maximum acceptable time to restore a service after an outage."),
     ("RPO","Recovery Point Objective: the maximum acceptable amount of data loss measured in time."),
     ("SEV1","Highest incident severity: critical outage or data breach requiring a 15 minute response."),
     ("PeopleHub","Northwind's HR system for leave, reviews and benefits."),
     ("ExpenseDesk","Tool used to submit and approve expense claims."),
     ("Voyager","Corporate travel booking portal."),
     ("OnCallBridge","Paging and escalation tool for on-call engineers."),
     ("PrivacyLog","Register of data subject requests and privacy incidents."),
     ("Cirrus Cloud","Northwind's SaaS analytics platform for device fleets."),
     ("Atlas Gateway","Industrial edge gateway that connects field devices to Cirrus Cloud."),
     ("DPO","Data Protection Officer, contact dpo@northwind.example."),
     ("ERG","Employee Resource Group funded with $5,000 per year."),
     ("PIP","Performance Improvement Plan lasting 60 days."),
     ("MFA","Multi-factor authentication, mandatory for all corporate systems."),
     ("Canary release","Deploying a release to 5% of traffic before full rollout."),
    ])
    cities = [o[1].split(" (")[0] for o in OFFICES]
    write_csv("office_locations", ["city","country","floors","capacity","opening_hours","security_phone"],
        [(o[1].split(" (")[0], o[2].split(", ")[-1], o[4], o[5], o[3], o[7]) for o in OFFICES])
    prods = [("Atlas Gateway AG-200","Hardware",4200),("Atlas Gateway AG-100","Hardware",2400),("Beacon Sensor BS-10","Hardware",89),
             ("Beacon Hub BH-5","Hardware",640),("Cirrus Cloud Starter","SaaS",49),("Cirrus Cloud Business","SaaS",199),
             ("Cirrus Alerts Add-on","SaaS",29),("Cirrus Analytics Pro","SaaS",99),("Field Installer Kit","Accessory",310),
             ("Solar Mount SM-2","Accessory",75),("DIN Rail Bracket","Accessory",18),("Antenna LoRa 868","Accessory",35),
             ("Premium Support Annual","Service",3600),("On-site Commissioning Day","Service",1800),("Training Workshop (2 days)","Service",4500),
             ("Extended Warranty AG-200 (per year)","Service",504),("Edge Compute Module EC-1","Hardware",980),
             ("Power Supply 24V","Accessory",52),("Cable Pack 10m","Accessory",24),("Data Retention Add-on 5 years","SaaS",149)]
    write_csv("pricing", ["sku","product","category","list_price_usd"], [(f"NW-{1000+i}",n,c,p) for i,(n,c,p) in enumerate(prods)])
    write_csv("product_catalog", ["sku","product","category","warranty_years","lead_time_days"],
        [(f"NW-{1000+i}",n,c,3 if c=="Hardware" else (1 if c=="Accessory" else 0), random.choice([5,7,10,14,21])) for i,(n,c,p) in enumerate(prods)])
    depts = [("Engineering","Priya Raman",210),("Product","Marcus Lee",35),("Sales","Elena Duarte",120),("Customer Support","Tomas Novak",90),
             ("HR","Aisha Khan",25),("Finance","Robert Chen",30),("Legal","Sofia Rossi",12),("IT","Daniel Okafor",40),("Security","Hannah Weiss",22),("Operations","Liam O'Connor",45)]
    write_csv("org_departments", ["department","head","headcount","budget_2026_usd_m"], [(d,h,n,round(n*0.21,1)) for d,h,n in depts])
    write_csv("training_catalog", ["course","audience","duration_hours","mandatory","due"], [
     ("Security Awareness","All staff",1.5,"Yes","Within 14 days of start; then annually"),("Code of Conduct","All staff",1,"Yes","Annually by Nov 30"),
     ("Data Privacy Essentials","All staff",1,"Yes","Within 14 days of start"),("Anti-Harassment","All staff",1,"Yes","Every 12 months"),
     ("Anti-Harassment for Managers","People managers",2,"Yes","Every 12 months"),("Secure Coding","Engineers",4,"Yes","Annually"),
     ("Incident Commander Training","On-call engineers",6,"Yes","Before joining rotation"),("Leading Hybrid Teams","People managers",3,"No",""),
     ("Negotiation Skills","Sales",8,"No",""),("Cirrus Cloud Certification","Support, Sales",12,"No",""),
     ("Financial Fluency","Non-finance managers",4,"No",""),("Public Speaking","All staff",3,"No","")])
    vend = ["Globex Assist","CloudBase","PagerLoop","SecureKey Inc","Voyager Travel","PrintWorks","BrightHR","DataVault","LogStream","NetCore","OfficeSupply Co","FleetCare","MailGuard","TalentBridge","SolarNet","AuditPlus"]
    write_csv("vendor_register", ["vendor","service","risk_tier","soc2_report","contract_end"],
        [(v, random.choice(["Cloud hosting","Insurance","Travel","Security tooling","HR software","Logging","Recruitment","Facilities"]),
          random.choice(["Tier 1","Tier 2","Tier 3"]), random.choice(["Yes","Yes","No"]), f"20{random.randint(27,29)}-{random.randint(1,12):02d}-28") for v in vend])
    write_csv("kpi_quarterly", ["quarter","revenue_usd_m","gross_margin_pct","nps","uptime_pct","headcount"], [
     ("2025-Q1",38.2,61.0,41,99.93,880),("2025-Q2",41.5,61.8,43,99.95,905),("2025-Q3",44.0,62.4,44,99.96,930),("2025-Q4",49.3,63.0,47,99.94,960),
     ("2026-Q1",52.1,63.5,48,99.97,985),("2026-Q2",56.8,64.1,50,99.95,1010),("2026-Q3",61.2,64.6,52,99.98,1040)])
    notes = []
    for i in range(24):
        v = f"4.{i//4}.{i%4}"
        notes.append((v, f"2026-{(i//2)%12+1:02d}-{(i%2)*14+7:02d}", random.choice(["Cirrus Cloud","Atlas Gateway firmware","Beacon firmware","Mobile app"]),
            random.choice(["Added anomaly alerts","Improved dashboard load time by 30%","Fixed MQTT reconnect bug","Added SSO group mapping","Security patch for TLS library","New export to Parquet","Reduced gateway boot time to 40 seconds","Added role-based access to reports"])))
    write_csv("release_notes", ["version","date","product","change"], notes)
    types = ["Login problem","Sensor offline","Billing question","Gateway reboot loop","Dashboard slow","Data export","SSO setup","Firmware update"]
    tick = []
    for i in range(60):
        pr = random.choice(["P1","P2","P3","P3","P4"]); plan = random.choice(["Starter","Business","Enterprise"])
        tick.append((f"T-{20250+i}", f"2026-{random.randint(1,11):02d}-{random.randint(1,28):02d}", plan, pr, random.choice(types),
                     round(random.uniform(0.2, 30), 1), random.choice(["Resolved","Resolved","Resolved","Closed","Open"])))
    write_csv("support_tickets", ["ticket","opened","plan","priority","category","hours_to_resolve","status"], tick)
    assets = []
    for i in range(50):
        c = random.choice(cities)
        assets.append((f"A-{3000+i}", random.choice(["Laptop","Monitor","Phone","Docking station"]), random.choice(["Dell","Lenovo","Apple","HP"]), c, f"20{random.randint(22,26)}-{random.randint(1,12):02d}", random.choice(["In use","In use","In stock","Retired"])))
    write_csv("it_asset_inventory", ["asset_id","type","vendor","location","purchase_month","status"], assets)

def make_pdfs():
    st = getSampleStyleSheet()
    for slug, (title, owner, secs) in PDFS.items():
        doc = SimpleDocTemplate(str(OUT/"pdf"/f"{slug}.pdf"), pagesize=letter, title=title, author="Northwind Dynamics")
        story = []
        for i, (h, t) in enumerate(secs):
            story += [Paragraph(f"Northwind Dynamics - {title}", st["Title"]), Paragraph(f"Owner: {owner} | Version 3.{len(secs)} | Effective January 1, 2026", st["Italic"]),
                      Spacer(1, 14), Paragraph(h, st["Heading2"]), Paragraph(t, st["BodyText"])]
            if i < len(secs)-1: story.append(PageBreak())
        doc.build(story)

def add_docx(slug, title, sections):
    d = Document(); d.core_properties.title = title; d.core_properties.author = "Northwind Dynamics"
    d.add_heading(title, 0)
    for h, paras in sections:
        d.add_heading(h, 1)
        for p in paras: d.add_paragraph(p)
    d.save(OUT/"docx"/f"{slug}.docx")

def main():
    for sub in ("pdf","docx","csv"):
        for f in (OUT/sub).glob("*"): f.unlink()
    make_pdfs()
    for slug,(t,s) in DOCX.items(): add_docx(slug,t,s)
    for o in OFFICES:
        t,s = office_doc(o); add_docx(f"office_guide_{o[0]}", t, s)
    make_csvs()
    files = sorted(OUT.rglob("*.*"))
    lines = ["# sources.md - corpus provenance", "",
             "All 52 documents are **synthetic**, generated by `scripts/generate_corpus.py` for the fictional company",
             "*Northwind Dynamics*. Facts (policies, prices, phone numbers) are invented for this exercise.",
             "Re-run the script to regenerate identical files (seeded).", "",
             "| # | File | Type | Origin | Owner/Topic |", "|---|------|------|--------|-------------|"]
    for i, f in enumerate(files, 1):
        slug = f.stem; owner = PDFS[slug][1] if slug in PDFS else ("Offices" if slug.startswith("office_guide") else ("Product/Ops" if f.suffix==".docx" else "Data tables"))
        lines.append(f"| {i} | `{f.relative_to(ROOT).as_posix()}` | {f.suffix[1:].upper()} | generated by scripts/generate_corpus.py | {owner} |")
    (ROOT/"sources.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
    print(f"generated {len(files)} files")
if __name__ == "__main__": main()
