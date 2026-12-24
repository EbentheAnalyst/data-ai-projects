"""Invents a group of clinics, saves its books, then writes each clinic's files the way that clinic's own system would.
Run: python make_group.py OUT   Makes OUT/landing (what the clinics send) and OUT/books (the answer key). Everything is made up."""
import csv, random, sys, unicodedata
from datetime import date, timedelta
from pathlib import Path

START, END = date(2023, 12, 1), date(2026, 11, 30)
DAYS = (END - START).days + 1

# key: (shared name, price, minutes, share of visits, names clinics use)
SERVICES = {
 "new_patient": ("New patient visit", 140, 40, 5, ["New patient visit", "Initial consult", "NP consult 40", "First appt - MD", "Intake visit", "Meet & greet w/ doctor"]),
 "follow_up": ("Follow-up visit", 75, 15, 16, ["Follow-up visit", "F/U appt", "Recheck", "Return visit MD", "Dr. follow up 15", "Subsequent visit"]),
 "walk_in": ("Walk-in visit", 85, 15, 10, ["Walk-in visit", "Walk in", "Drop-in MD", "Same day - no appt", "WI consult", "Urgent same-day"]),
 "virtual": ("Virtual visit", 60, 15, 6, ["Virtual visit", "Phone consult", "Telehealth", "Video appt", "Tele-visit MD", "Online consult"]),
 "physical": ("Annual physical", 190, 45, 4, ["Annual physical", "Complete exam", "CPX", "Yearly check-up", "Full medical 45", "Periodic health exam"]),
 "well_baby": ("Well-baby visit", 95, 30, 2, ["Well-baby visit", "Baby check", "Infant wellness", "18 mo. visit", "WBV", "Newborn check"]),
 "flu_shot": ("Flu shot", 25, 10, 5, ["Flu shot", "Influenza vacc", "Flu vax", "Flu imm.", "Seasonal flu inj", "Fluzone"]),
 "covid_shot": ("COVID-19 shot", 25, 10, 3, ["COVID-19 shot", "Covid vacc", "Covid booster", "Pfizer dose", "C19 imm.", "Spikevax"]),
 "child_vaccine": ("Childhood vaccination", 30, 10, 2, ["Childhood vaccination", "MMR", "Peds immunization", "DTaP needle", "Kids shots", "School vaccines"]),
 "travel_vaccine": ("Travel vaccination", 95, 15, 1, ["Travel vaccination", "Yellow fever inj", "Twinrix", "Hep A/B travel", "Typhoid shot", "Travel needle"]),
 "travel_consult": ("Travel health consultation", 70, 20, 1, ["Travel health consultation", "Travel advice", "Pre-trip consult", "Travel clinic appt", "Trip health review", "Travel med consult"]),
 "blood_draw": ("Blood draw", 35, 10, 6, ["Blood draw", "Bloodwork", "Venipuncture", "Lab draw", "Phlebotomy", "BW collection"]),
 "urine_test": ("Urine test", 22, 5, 2, ["Urine test", "U/A", "Urinalysis", "Urine dip", "UA dipstick", "Midstream sample"]),
 "throat_swab": ("Throat swab", 28, 5, 1, ["Throat swab", "Strep test", "Rapid strep", "Strep A swab", "Throat culture", "RADT strep"]),
 "ecg": ("Heart tracing (ECG)", 65, 15, 2, ["ECG", "EKG 12 lead", "Heart tracing", "12-lead", "Cardiogram", "Resting ECG"]),
 "breathing_test": ("Breathing test", 80, 20, 1, ["Breathing test", "Spirometry", "PFT", "Lung function", "Asthma puff test", "Spiro pre/post"]),
 "ultrasound": ("Ultrasound", 210, 30, 2, ["Ultrasound", "U/S abdo", "Sono", "US scan 30", "Pelvic u/s", "Echography"]),
 "xray": ("X-ray", 95, 15, 2, ["X-ray", "Radiograph", "XR chest", "Xray 2 views", "CXR", "Plain film"]),
 "bp_check": ("Blood pressure check", 20, 5, 2, ["Blood pressure check", "BP chk", "Nurse BP", "BP reading", "Hypertension check", "Pressure check RN"]),
 "diabetes": ("Diabetes review", 90, 30, 2, ["Diabetes review", "DM f/u", "Sugar clinic", "A1C visit", "Diabetic checkup", "DM education RN"]),
 "ear_wax": ("Ear wax removal", 55, 15, 1, ["Ear wax removal", "Ear syringe", "Cerumen removal", "Ear flush", "Ear irrigation", "Wax out"]),
 "wart": ("Wart treatment", 60, 10, 1, ["Wart treatment", "Liquid nitrogen", "Cryo", "Wart freeze", "LN2 application", "Verruca tx"]),
 "mole": ("Mole removal", 220, 30, 1, ["Mole removal", "Skin excision", "Lesion removal", "Nevus excision", "Shave excision", "Mole off"]),
 "stitches": ("Stitches", 160, 30, 1, ["Stitches", "Laceration repair", "Suture", "Sutures simple", "Cut repair", "Lac rep"]),
 "stitch_removal": ("Stitch removal", 30, 10, 1, ["Stitch removal", "Suture removal", "S/R", "Sutures out", "Staples out", "Remove stitches RN"]),
 "wound_care": ("Wound care", 50, 20, 2, ["Wound care", "Dressing change", "Drsg chg", "Bandage change", "Burn dressing", "Wound chk + pack"]),
 "joint_injection": ("Joint injection", 145, 20, 1, ["Joint injection", "Cortisone shot", "Knee inj", "Steroid inj", "Kenalog inj", "Shoulder injection"]),
 "allergy_test": ("Allergy test", 175, 45, 1, ["Allergy test", "Skin prick", "Scratch test", "Allergen panel", "Env. allergy testing", "SPT"]),
 "physio_first": ("Physiotherapy, first visit", 120, 60, 3, ["Physiotherapy first visit", "Physio assessment", "PT initial", "PT eval 60", "Physio - new", "PT Ax"]),
 "physio_next": ("Physiotherapy, follow-up", 85, 30, 9, ["Physiotherapy follow-up", "Physio treatment", "PT subsequent", "PT tx 30", "Physio - return", "PT Rx"]),
 "massage_short": ("Massage, 30 minutes", 70, 30, 3, ["Massage 30 min", "RMT 30", "Massage half hour", "Short massage", "RMT - 1/2 hr", "Massage therapy"]),
 "massage_long": ("Massage, 60 minutes", 115, 60, 4, ["Massage 60 min", "RMT 60", "Massage 1 hour", "Long massage", "RMT - 1 hr", "Massage therapy"]),
 "chiro": ("Chiropractic treatment", 65, 15, 3, ["Chiropractic treatment", "Chiro adj", "Spinal adjustment", "DC visit", "Adjustment 15", "Chiro regular"]),
 "orthotics": ("Custom orthotics", 450, 30, 1, ["Custom orthotics", "Orthotic pair", "Insoles - custom", "Gait scan + orthotics", "Foot orthoses", "Arch supports"]),
 "counselling": ("Counselling", 165, 50, 3, ["Counselling", "Therapy session", "MSW 50 min", "Psychotherapy", "Talk therapy", "Mental health session"]),
 "dietitian": ("Dietitian visit", 95, 45, 1, ["Dietitian visit", "Nutrition consult", "RD appt", "Diet counsel", "Meal planning RD", "Nutritionist"]),
 "foot_care": ("Foot care", 60, 40, 2, ["Foot care", "Nail trim RN", "Diabetic foot care", "Toenail care", "Foot nurse", "Callus care"]),
 "renewal": ("Prescription renewal", 25, 5, 3, ["Prescription renewal", "Rx refill", "Repeat Rx", "Med renewal", "Rx - no visit", "Script renewal"]),
 "form": ("Form or note", 30, 5, 2, ["Form or note", "Sick note", "Doctor's letter", "Insurance form", "Work note", "Camp form"]),
 "missed_fee": ("Missed appointment fee", 40, 0, 0, ["Missed appointment fee", "No show fee", "NS charge", "Late cancel", "DNA fee", "Missed appt $"]),
}
VAGUE = ["Misc", "Package A", "Special 1", "Old code", "Dr. K usual", "Item 7", "Promo", "Other - see notes"]
FIRST = "Aaliyah Abena Adam Ahmed Aisha Alex Alice Amara Amir Ana Andre Anika Arjun Ben Bianca Carlos Carmen Chen Chloe Claire Daniel David Devon Diego Elena Elise Emma Eric Esi Ethan Eva Farah Felix Fiona Gabriel Grace Hana Hannah Hugo Ines Isaac Isabel Ivan Jack James Jasmine Jin Jonah Jose Julia Kai Karim Kate Kofi Kwame Lara Laura Leah Leo Liam Lina Lucas Lucy Maria Mark Maya Mei Michael Mina Mohamed Nadia Nathan Nina Noah Nora Olivia Omar Oscar Paul Priya Rachel Rafael Rania Ravi Rosa Ryan Sam Sara Sofia Tariq Theo Tina Tom Uma Victor Wei Yara Yusuf Zara Zoe Benoît Chloé Élodie François Hélène Jérôme Mélanie Noémie Renée Zoé".split()
LAST = "Adams Addo Ahmed Ali Allen Asante Baker Banerjee Barnes Bell Bennett Boateng Bouchard Brown Campbell Carter Chan Chang Chen Clark Cohen Collins Cook Cooper Costa Cruz Das Davis Desai Diaz Dubois Edwards Evans Fernandes Fernandez Fischer Foster Fraser Gagnon Garcia Gauthier Gill Gomez Gonzalez Gordon Graham Grant Green Gupta Hall Harris Hassan Hill Ho Hughes Hussain Ibrahim Jackson Jensen Johnson Jones Joseph Kaur Kelly Khan Kim King Kumar Lam Lavoie Leblanc Lee Levesque Lewis Li Lin Liu Lopez MacDonald Martin Martinez Mensah Miller Mitchell Moore Morgan Morin Morris Murphy Nguyen Novak Ouellet Owusu Park Patel Pelletier Perez Phillips Pham Reid Rivera Roberts Robinson Rossi Roy Russell Sandhu Santos Scott Shah Sharma Silva Singh Smith Stewart Sullivan Suzuki Tan Taylor Thomas Thompson Tran Tremblay Turner Walker Wang Watson White Williams Wilson Wong Wood Wright Wu Yang Young Zhang Côté Bélanger Lefèvre".split()
SHORT = {"Alex": "Al", "Benjamin": "Ben", "Daniel": "Dan", "David": "Dave", "Gabriel": "Gabe", "Isabel": "Izzy", "James": "Jim", "Kate": "Katie", "Lucas": "Luke", "Michael": "Mike", "Mohamed": "Mo", "Nathan": "Nate", "Rachel": "Rach", "Sam": "Sammy", "Tom": "Tommy", "Victor": "Vic"}

plain = lambda t: unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
cents = lambda c: f"{c // 100}.{c % 100:02d}"


def system_of(clinic):
    return "E" if clinic == 42 else "A" if clinic == 41 or clinic <= 14 else "B" if clinic <= 25 else "C" if clinic <= 34 else "D"


def typo(r, t):
    if len(t) < 5: return t
    i = r.randrange(1, len(t) - 2)
    return t[:i] + t[i + 1] + t[i] + t[i + 2:]


def price_list(r, clinic, size):
    """The clinic's own list: [(code, name, cents, minutes, shared service)]."""
    style = r.choice(["title", "upper", "cut", "tagged", "lower"])
    level = r.uniform(.85, 1.2)
    keys = [k for k in SERVICES if k == "follow_up" or r.random() < .85]
    keys += r.sample(keys, r.randint(2, 5))  # the same service, listed twice under another name
    r.shuffle(keys)
    items, used = [], set()
    for n, k in enumerate(keys):
        _, price, mins, _, words = SERVICES[k]
        names = [x for x in words if x not in used]
        if not names: continue
        name = r.choice(names); used.add(name)
        if r.random() < .02:
            name = r.choice([v for v in VAGUE if v not in used]); used.add(name)
        elif r.random() < .05: name = typo(r, name)
        if style == "upper": name = name.upper()
        if style == "cut": name = name.upper()[:14].strip()
        if style == "tagged": name = f"{r.choice(['MD', 'RN', 'GEN', 'SVC'])}-{name}"
        if style == "lower": name = name.lower()
        code = {"A": f"P{100 + n}", "B": f"{1000 + n * 5}", "C": "".join(c for c in plain(name).upper() if c.isalpha())[:3] + str(n), "D": f"{n + 1:03d}", "E": f"S-{n + 1:02d}"}[system_of(clinic)]
        items.append((code, name, round(price * level * r.uniform(.93, 1.07)) * 100, max(0, mins + r.choice([0, 0, 0, 5, -5]) if mins > 10 else mins), k))
    return items


def main(out, clinics=42):
    r = random.Random(20261130)
    out = Path(out)
    (out / "books").mkdir(parents=True, exist_ok=True)
    bw = {n: csv.writer(open(out / "books" / f"{n}.csv", "w", newline="", encoding="utf-8")) for n in ("services", "price_lists", "files", "lines")}
    bw["services"].writerow(["service", "name"]); bw["services"].writerows((k, v[0]) for k, v in SERVICES.items())
    bw["price_lists"].writerow(["clinic", "code", "name", "service"])
    bw["files"].writerow(["clinic", "patient_file", "person"])
    bw["lines"].writerow(["clinic", "line_id", "person", "day", "service", "seen", "voided", "revenue_cents"])
    people, next_person = {}, 1

    def new_person():
        nonlocal next_person
        pid = next_person; next_person += 1
        people[pid] = (r.choice(FIRST), r.choice(LAST), date(2024, 1, 1) - timedelta(days=r.randrange(30, 32000)), f"{r.choice(['416', '905', '519', '613', '705'])}555{r.randrange(10000):04d}")
        return pid

    for c in range(1, clinics + 1):
        s = system_of(c)
        size = int(min(4200, max(700, r.lognormvariate(7.45, .42))))
        items = price_list(r, c, size)
        price = {i[0]: i for i in items}
        for code, name, *_, k in items: bw["price_lists"].writerow([c, code, name, k])
        by_weight = [(i, SERVICES[i[4]][3] + .3) for i in items if i[4] != "missed_fee"]
        # Who comes here. About one in twelve already uses another clinic in the group.
        members, old = [], [p for p in people]
        for _ in range(size): members.append(r.choice(old) if old and r.random() < .08 else new_person())
        members = list(dict.fromkeys(members))
        files, n = [], 0
        for p in members:
            for _ in range(2 if r.random() < .015 else 1):  # some people have two files at the same clinic
                n += 1; files.append((n, p))
        fid = {"A": lambda n: f"{n:06d}", "B": lambda n: f"PT{n}", "C": lambda n: str(500000 + n * 3), "D": lambda n: f"{n}-{c:02d}", "E": lambda n: f"D{n:05d}"}[s]
        rows_p, rows_v, line, appt, inv = [], [], 0, 0, 0
        for n, p in files:
            first, last, born, phone = people[p]
            if r.random() < .03 and first in SHORT: first = SHORT[first]
            if r.random() < .01: last = typo(r, last)
            if r.random() < .10: phone = f"647555{r.randrange(10000):04d}"
            if s in "BD": first, last = plain(first), plain(last)
            ph = {"A": f"({phone[:3]}) {phone[3:6]}-{phone[6:]}", "B": phone, "C": f"{phone[:3]}-{phone[3:6]}-{phone[6:]}", "D": f"+1{phone}", "E": f"{phone[:3]} {phone[3:6]} {phone[6:]}"}[s]
            f = fid(n)
            bw["files"].writerow([c, f, p])
            rows_p.append({"A": [f, first, last, born.isoformat(), ph], "B": [f, f"{last.upper()}, {first.upper()}", born.strftime("%d/%m/%Y"), ph],
                           "C": [f, f"{first} {last}", born.strftime("%m/%d/%Y"), ph], "D": [f, last.upper(), first.upper(), born.strftime("%Y%m%d"), ph],
                           "E": [f, last, first, born.strftime("%d-%b-%Y"), ph]}[s])
            if r.random() < .04: continue  # registered, never came
            begin = r.randrange(-500, DAYS - 20)
            stop = min(DAYS, begin + int(r.expovariate(1 / 700)) + 1)
            gap = r.uniform(40, 240)
            t = begin + r.random() * gap
            while t < stop:
                if t >= 0:
                    day = START + timedelta(days=int(t))
                    for again in range(2 if r.random() < .07 else 1):  # sometimes two bookings on one day
                        appt += 1; inv += 1
                        status = r.choices(["seen", "missed", "cancelled"], [88, 5, 7])[0]
                        for k in range(r.choices([1, 2, 3], [62, 28, 10])[0]):
                            it = r.choices([b[0] for b in by_weight], [b[1] for b in by_weight])[0]
                            if k and r.random() < .3: inv += 1  # a second invoice for the same visit
                            line += 1
                            full = it[2]
                            off = full * r.choice([10, 15, 20]) // 100 if r.random() < .15 else 0
                            void = r.random() < .025
                            net, seen = full - off, status == "seen"
                            taxed = net + (net * 5 + 50) // 100
                            d = {"A": day.isoformat(), "B": day.strftime("%d/%m/%Y"), "C": day.strftime("%m/%d/%Y"), "D": day.strftime("%Y%m%d"), "E": day.strftime("%d-%b-%Y")}[s]
                            st = {"A": {"seen": "COMP", "missed": "NS", "cancelled": "CXL"}, "B": {"seen": "3", "missed": "7", "cancelled": "9"},
                                  "C": {"seen": r.choice(["Arrived", "Done"]), "missed": "No show", "cancelled": "Cancelled"},
                                  "D": {"seen": "F", "missed": "M", "cancelled": "X"}, "E": {"seen": "Attended", "missed": "DNA", "cancelled": "Withdrawn"}}[s][status]
                            lid = str(line)
                            v = {"A": "Y" if void else "N", "B": "1" if void else "0", "C": "VOID" if void else "", "D": "R" if void else "S", "E": "Reversed" if void else "Posted"}[s]
                            rows_v.append({"A": [lid, appt, inv, f, d, it[0], st, cents(net), v], "B": [lid, inv, appt, f, d, it[0], st, taxed, v],
                                           "C": [lid, appt, f, d, it[0], st, f"${cents(full)}", f"${cents(off)}", v, inv], "D": [lid, f, appt, inv, d, it[0], st, v, cents(net)],
                                           "E": [lid, appt, f, d, it[0], st, f"{cents(taxed)} CAD", v, inv]}[s])
                            bw["lines"].writerow([c, lid, p, day.isoformat(), it[4], int(seen), int(void), net if seen and not void else 0])
                t += max(1, r.expovariate(1 / gap))
        money = lambda x: {"A": cents(x), "B": x, "C": f"${cents(x)}", "D": cents(x), "E": f"{cents(x)} CAD"}[s]
        heads = {
          "patients": {"A": "patient_no first_name last_name birth_date phone", "B": "PTID PTNAME DOB TEL", "C": "ChartID|Full Name|Birthday|Contact Number", "D": "FILE_NO SURNAME GIVEN BIRTH PH1", "E": "MRN Family Forename Born Mobile"},
          "visits": {"A": "line_id appt_id invoice_id patient_no visit_date item_code status amount is_void", "B": "LN INVNO APPTNO PTID SVCDT PROC STAT AMT_CENTS VOIDED", "C": "Row|Booking|ChartID|Date|Item|Outcome|Price|Discount|Flag|Receipt", "D": "SEQ FILE_NO APPT INV DT SVC ST TYP AMT", "E": "Ref Encounter MRN SvcDay Act Disposition ChargeIncTax Posting Bill"},
          "prices": {"A": "item_code description price minutes", "B": "PROC DESCR FEE_CENTS MINS", "C": "Item|Item Name|List Price|Duration", "D": "SVC TXT FEE DUR", "E": "Act ActLabel StdCharge Slot"}}
        for kind, rows in (("patients", rows_p), ("visits", rows_v), ("prices", [[i[0], i[1], money(i[2]), i[3]] for i in items])):
            h = heads[kind][s]
            folder = out / "landing" / kind; folder.mkdir(parents=True, exist_ok=True)
            with open(folder / f"clinic_{c:02d}_{s}.csv", "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh); w.writerow(h.split("|") if "|" in h else h.split()); w.writerows(rows)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "out")
