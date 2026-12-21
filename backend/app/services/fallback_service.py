"""Transparent heuristic fallback analyser used only when Gemini is unavailable."""

from __future__ import annotations

import re
from typing import Any

FALLBACK_NOTICE = (
    "Basic analysis mode — AI service temporarily unavailable. "
    "Some results may be less comprehensive."
)

_PROJECT_TYPE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("E-Commerce Clothing Store", re.compile(r"\b(e-?commerce|online store|shop)\b.*\b(clothing|fashion|apparel|garment|dress)\b|\b(clothing|fashion|apparel)\b.*\b(e-?commerce|online store|website|shop)\b", re.I)),
    ("E-Commerce Website", re.compile(r"\b(e-?commerce|online store|shopping cart|buy online|sell online|marketplace)\b", re.I)),
    ("Booking & Scheduling Platform", re.compile(r"\b(booking|appointment|reservation|schedule)\b", re.I)),
    ("Portfolio Website", re.compile(r"\b(portfolio|personal website|showcase my work)\b", re.I)),
    ("Restaurant Website & Ordering", re.compile(r"\b(restaurant|cafe|food delivery|menu online|catering)\b", re.I)),
    ("SaaS Web Application", re.compile(r"\b(saas|subscription platform|multi-tenant|b2b dashboard)\b", re.I)),
    ("Mobile Application", re.compile(r"\b(mobile app|android app|ios app|flutter|react native)\b", re.I)),
    ("Learning Management Platform", re.compile(r"\b(lms|online course|e-?learning|student portal)\b", re.I)),
    ("Healthcare / Clinic Portal", re.compile(r"\b(clinic|hospital|patient portal|doctor|telemedicine)\b", re.I)),
    ("Real Estate Platform", re.compile(r"\b(real estate|property listing|rental portal)\b", re.I)),
    ("Web Application", re.compile(r"\b(web app|web application|dashboard|portal|platform)\b", re.I)),
    ("Website Project", re.compile(r"\b(website|site|landing page)\b", re.I)),
]

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")


def _split_sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE_SPLIT.split(text) if s.strip()]


def _find_sentence(sentences: list[str], pattern: re.Pattern[str]) -> str | None:
    for sentence in sentences:
        if pattern.search(sentence):
            return sentence
    return None


def _is_negated(sentence: str, keyword_pattern: re.Pattern[str]) -> bool:
    neg = re.compile(
        r"\b(do not need|don't need|no need for|without|not required|don't want|do not want|no)\b",
        re.I,
    )
    return bool(neg.search(sentence) and keyword_pattern.search(sentence))


def run_fallback_analysis(client_request: str) -> dict[str, Any]:
    """Deterministic, evidence-locked fallback analysis matching the Gemini payload schema."""
    sentences = _split_sentences(client_request)
    lower_text = client_request.lower()

    # Determine project title
    project_title = "Client Project Brief"
    for label, pattern in _PROJECT_TYPE_PATTERNS:
        if pattern.search(client_request):
            project_title = label
            break

    reqs: list[dict[str, Any]] = []
    questions: list[dict[str, Any]] = []
    deliverables: list[dict[str, Any]] = []
    req_idx = 1
    q_idx = 1
    del_idx = 1

    def add_req(
        category: str,
        statement: str,
        status: str,
        evidence: str | None,
        explanation: str,
    ) -> str:
        nonlocal req_idx
        rid = f"req_{req_idx:03d}"
        req_idx += 1
        reqs.append(
            {
                "id": rid,
                "category": category,
                "statement": statement,
                "status": status,
                "evidence": evidence if status != "missing" else None,
                "explanation": explanation,
                "source_type": "original_request" if status != "missing" else "ai_inferred",
            }
        )
        return rid

    def add_q(
        question: str,
        rel_id: str | None,
        explanation: str,
        scope: int,
        timeline: int,
        cost: int,
    ) -> None:
        nonlocal q_idx
        questions.append(
            {
                "id": f"q_{q_idx:03d}",
                "question": question,
                "related_requirement_id": rel_id,
                "explanation": explanation,
                "scope_impact": scope,
                "timeline_impact": timeline,
                "cost_impact": cost,
            }
        )
        q_idx += 1

    def add_del(title: str, description: str, rel_id: str | None, source: str = "suggested") -> None:
        nonlocal del_idx
        deliverables.append(
            {
                "id": f"del_{del_idx:03d}",
                "title": title,
                "description": description,
                "related_requirement_id": rel_id,
                "source": source,
            }
        )
        del_idx += 1

    # 1. Project Goal
    goal_pat = re.compile(r"\b(i need|we need|want to build|looking for|build a|create a|develop a|website|app|platform|store|portal)\b", re.I)
    goal_sent = _find_sentence(sentences, goal_pat)
    if goal_sent and len(goal_sent.split()) >= 5:
        goal_id = add_req(
            "project_goal",
            f"Build a {project_title.lower()} matching the client's stated purpose",
            "confirmed",
            goal_sent,
            "The client explicitly states the core project objective.",
        )
    elif goal_sent:
        goal_id = add_req(
            "project_goal",
            "Project goal is only briefly mentioned without clear business outcomes",
            "unclear",
            goal_sent,
            "The request names a project type but lacks target audience and measurable success goals.",
        )
        add_q(
            "What is the primary business goal and who is the target audience for this project?",
            goal_id,
            "Clear objectives guide architecture, UX hierarchy, and feature priorities.",
            3,
            1,
            2,
        )
    else:
        goal_id = add_req(
            "project_goal",
            "Primary business objective and target audience are not defined",
            "missing",
            None,
            "No clear project objective was found in the request.",
        )
        add_q(
            "What specific problem should this project solve, and who will be its main users?",
            goal_id,
            "Without a clear goal, scope and solution design cannot be locked.",
            3,
            2,
            2,
        )

    # 2. Pages / Screens
    pages_pat = re.compile(r"\b(home\s*page|about\s*page|contact\s*page|landing\s*page|admin\s*panel|dashboard|product\s*page|checkout|profile\s*page|pages?|screens?|portal)\b", re.I)
    pages_sent = _find_sentence(sentences, pages_pat)
    if pages_sent:
        has_specific_list = bool(re.search(r"\b(home|about|contact|faq|pricing|checkout|cart|catalog|profile)\b", pages_sent, re.I))
        if has_specific_list and len(re.findall(r"\b(home|about|contact|faq|pricing|checkout|cart|catalog|profile|admin|dashboard)\b", pages_sent, re.I)) >= 3:
            pages_id = add_req(
                "pages_screens",
                "Core pages and screens are outlined in the request",
                "confirmed",
                pages_sent,
                "Multiple specific screens or pages are named.",
            )
        else:
            pages_id = add_req(
                "pages_screens",
                "Some screens or admin areas are mentioned, but the full sitemap is incomplete",
                "unclear",
                pages_sent,
                "The request mentions at least one area/panel without listing all required customer and admin screens.",
            )
            add_q(
                "Can you confirm the complete list of pages/screens needed (e.g., Home, Catalog, Product Detail, Cart, Checkout, Account, Admin views)?",
                pages_id,
                "Page count directly drives UI design effort, routing, and development hours.",
                3,
                2,
                2,
            )
    else:
        pages_id = add_req(
            "pages_screens",
            "Required pages, screens, and navigation structure are not specified",
            "missing",
            None,
            "No list of pages or screens was provided in the request.",
        )
        add_q(
            "Which exact pages or screens should be included in the initial release?",
            pages_id,
            "Screen inventory is essential for accurate design and build estimates.",
            3,
            2,
            2,
        )

    # 3. Features (careful negation awareness!)
    feat_found = False

    # Browse / catalog
    browse_pat = re.compile(r"\b(browse|catalog|search|filter|listing|products?)\b", re.I)
    browse_sent = _find_sentence(sentences, browse_pat)
    if browse_sent and not _is_negated(browse_sent, browse_pat):
        feat_found = True
        b_id = add_req(
            "features",
            "Customers can browse products or listings",
            "confirmed",
            browse_sent,
            "Explicitly requested in the client message.",
        )
        add_del("Product / Content Browsing UI", "Catalog listing and detail views.", b_id, "explicit")

    # Purchase / payments
    pay_pat = re.compile(r"\b(payment\s*gateway|online\s*payments?|stripe|razorpay|paypal|checkout|purchase|buy\s+online)\b", re.I)
    pay_sent = _find_sentence(sentences, pay_pat)
    if pay_sent:
        feat_found = True
        if _is_negated(pay_sent, pay_pat):
            add_req(
                "features",
                "Client explicitly noted a payment gateway is not required",
                "confirmed",
                pay_sent,
                "Preserves the client's explicit exclusion verbatim.",
            )
        else:
            has_provider = bool(re.search(r"\b(stripe|razorpay|paypal|paytm|upi|square|cod|cash on delivery)\b", pay_sent, re.I))
            if has_provider:
                p_id = add_req(
                    "features",
                    "Online payment processing with specified payment method/provider",
                    "confirmed",
                    pay_sent,
                    "Payment capability and provider/method are explicitly named.",
                )
            else:
                p_id = add_req(
                    "features",
                    "Online purchasing / payment workflow needs provider and method details",
                    "unclear",
                    pay_sent,
                    "Purchasing is mentioned, but payment gateway (e.g., Razorpay, Stripe, UPI, COD), tax, and invoice flow are not specified.",
                )
                add_q(
                    "Which payment gateway and methods should be supported (e.g., Razorpay, Stripe, UPI, cards, Cash on Delivery)?",
                    p_id,
                    "Payment integration affects compliance, API setup, testing, and transaction fees.",
                    3,
                    2,
                    3,
                )
            add_del("Checkout & Payment Integration", "Shopping cart, order summary, and payment gateway setup.", p_id, "suggested")

    # Admin panel
    admin_pat = re.compile(r"\b(admin\s*panel|admin\s*dashboard|manage\s+products|manage\s+orders|back\s*office|cms)\b", re.I)
    admin_sent = _find_sentence(sentences, admin_pat)
    if admin_sent and not _is_negated(admin_sent, admin_pat):
        feat_found = True
        a_id = add_req(
            "features",
            "Admin panel to manage core business data and orders",
            "confirmed",
            admin_sent,
            "Admin management capability is explicitly requested.",
        )
        add_del("Admin Management Panel", "CRUD interfaces for managing catalog items, records, or orders.", a_id, "explicit")
        add_q(
            "What exact permissions and roles should the admin panel support (e.g., single admin vs staff roles, inventory alerts, refund actions, CSV exports)?",
            a_id,
            "Admin complexity varies significantly based on roles, workflows, and reporting needs.",
            2,
            2,
            2,
        )

    # Mobile / responsiveness
    mob_pat = re.compile(r"\b(mobile|responsive|smartphone|tablet|ios|android)\b", re.I)
    mob_sent = _find_sentence(sentences, mob_pat)
    if mob_sent and not _is_negated(mob_sent, mob_pat):
        feat_found = True
        m_id = add_req(
            "features",
            "Solution must work properly on mobile devices",
            "confirmed",
            mob_sent,
            "Mobile compatibility is explicitly stated.",
        )
        add_del("Responsive Mobile Layout", "Mobile-friendly UI layouts tested across phone and tablet breakpoints.", m_id, "explicit")

    # Login / auth
    auth_pat = re.compile(r"\b(login|sign\s*up|authentication|user\s*accounts?|register)\b", re.I)
    auth_sent = _find_sentence(sentences, auth_pat)
    if auth_sent and not _is_negated(auth_sent, auth_pat):
        feat_found = True
        add_req(
            "features",
            "User authentication / account management mentioned without flow specifics",
            "unclear",
            auth_sent,
            "Specify whether email/password, OTP, Google sign-in, or guest checkout is required.",
        )

    # E-commerce domain gaps (delivery, shipping, returns)
    if "e-commerce" in project_title.lower() or "purchase" in lower_text or "orders" in lower_text:
        if not re.search(r"\b(shipping|delivery|courier|return\s*policy|refund)\b", lower_text):
            ship_id = add_req(
                "features",
                "Shipping, delivery rules, tax, and return/refund policies are missing",
                "missing",
                None,
                "E-commerce orders require defined delivery regions, shipping costs, cancellation, and return workflows.",
            )
            add_q(
                "What are your shipping regions, delivery fee rules, tax/GST handling, and return or cancellation policies?",
                ship_id,
                "Logistics and refund rules directly shape checkout calculations and order statuses.",
                3,
                1,
                2,
            )

    if not feat_found:
        f_id = add_req(
            "features",
            "Core functional features and third-party integrations are not specified",
            "missing",
            None,
            "No concrete features or user workflows were described in the request.",
        )
        add_q(
            "What are the must-have features for the first version (MVP) vs nice-to-have features for later?",
            f_id,
            "Defining MVP features prevents scope creep and anchors development estimates.",
            3,
            3,
            3,
        )

    # 4. Content
    content_pat = re.compile(r"\b(photos?|images?|videos?|copy|content|logo|branding|descriptions?|text)\b", re.I)
    content_sent = _find_sentence(sentences, content_pat)
    if content_sent:
        if re.search(r"\b(i will provide|we will provide|client will provide|already have|have the)\b", content_sent, re.I):
            c_id = add_req(
                "content",
                "Client will provide initial visual/content assets",
                "confirmed",
                content_sent,
                "Content ownership for mentioned assets is explicitly assigned to the client.",
            )
            add_q(
                "Will you also provide product descriptions, brand logo, privacy policy, and terms & conditions, or should we assist with them?",
                c_id,
                "Missing copy or legal pages often delay final launch.",
                1,
                2,
                1,
            )
        else:
            add_req(
                "content",
                "Content assets are mentioned without confirming ownership or delivery dates",
                "unclear",
                content_sent,
                "Clarify who supplies final text, photography, and branding assets.",
            )
    else:
        c_id = add_req(
            "content",
            "Content responsibilities (text, photos, branding, legal pages) are not specified",
            "missing",
            None,
            "Unclear whether the client or delivery team supplies copy, media, and brand assets.",
        )
        add_q(
            "Who will provide the text copy, product/brand images, logo, and legal policies, and when will they be ready?",
            c_id,
            "Unassigned content responsibilities frequently stall QA and launch.",
            1,
            2,
            1,
        )

    # 5. Deadline
    deadline_pat = re.compile(
        r"\b(deadline|launch|complete(?:d)?|deliver(?:y|ed)?|by\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|\d{1,2})|"
        r"within\s+\d+\s+(?:days?|weeks?|months?)|soon|asap|urgent|next\s+(?:week|month)|this\s+month|timeline)\b",
        re.I,
    )
    deadline_sent = _find_sentence(sentences, deadline_pat)
    if deadline_sent:
        is_specific_date = bool(
            re.search(
                r"\b(\d+\s+(?:days?|weeks?|months?)|20\d{2}|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2})\b",
                deadline_sent,
                re.I,
            )
        )
        if is_specific_date:
            add_req(
                "deadline",
                "Target delivery timeline is specified",
                "confirmed",
                deadline_sent,
                "A concrete timeframe or date is stated in the client request.",
            )
        else:
            d_id = add_req(
                "deadline",
                "Desired timeline is vague and lacks a firm target launch date",
                "unclear",
                deadline_sent,
                "Relative terms like 'soon' or 'ASAP' cannot be converted into a milestone schedule.",
            )
            add_q(
                "What exact target launch date or number of weeks are you aiming for, and are there any fixed business deadlines?",
                d_id,
                "A concrete deadline determines staffing, MVP phasing, and delivery milestones.",
                1,
                3,
                2,
            )
    else:
        d_id = add_req(
            "deadline",
            "Project deadline and milestone dates are not specified",
            "missing",
            None,
            "No launch date, sprint cadence, or delivery window was provided.",
        )
        add_q(
            "When do you need this project launched, and are there any intermediate milestone deadlines?",
            d_id,
            "Timeline directly drives sprint planning and resource allocation.",
            1,
            3,
            2,
        )

    # 6. Budget
    budget_pat = re.compile(r"\b(budget|cost|price|pricing|\$|₹|inr|usd|rupees?|dollars?|lakh|thousand|spend|funding)\b", re.I)
    budget_sent = _find_sentence(sentences, budget_pat)
    if budget_sent:
        has_number = bool(re.search(r"(\$|₹|inr|usd)\s*\d|\d[\d,]*\s*(k|lakh|thousand|inr|usd|dollars?|rupees?)", budget_sent, re.I))
        undecided = bool(re.search(r"\b(not decided|haven't decided|undecided|tbd|not sure|no idea|flexible)\b", budget_sent, re.I))
        if has_number and not undecided:
            add_req(
                "budget",
                "Client stated an estimated project budget",
                "confirmed",
                budget_sent,
                "A numeric budget figure or range is provided.",
            )
        elif undecided:
            bgt_id = add_req(
                "budget",
                "Budget has not been decided yet",
                "missing",
                None,
                "Client explicitly mentioned the budget is undecided (no usable budget constraint yet).",
            )
            add_q(
                "What approximate budget range are you comfortable allocating for design, development, and third-party hosting/services?",
                bgt_id,
                "Budget clarity helps recommend the right technical approach and phased MVP scope.",
                2,
                1,
                3,
            )
        else:
            bgt_id = add_req(
                "budget",
                "Budget is referenced without a concrete range or currency",
                "unclear",
                budget_sent,
                "Need an explicit range covering build and recurring hosting/API costs.",
            )
            add_q(
                "Can you share an estimated budget range (one-time build plus monthly operating costs)?",
                bgt_id,
                "Determines whether custom build or off-the-shelf tooling is most appropriate.",
                2,
                1,
                3,
            )
    else:
        bgt_id = add_req(
            "budget",
            "Project budget and recurring cost expectations are missing",
            "missing",
            None,
            "No budget range, currency, or hosting cost expectation was included.",
        )
        add_q(
            "What is your target budget range for building and maintaining this project?",
            bgt_id,
            "Prevents misaligned proposals and helps prioritize core features.",
            2,
            1,
            3,
        )

    # 7. Definition of Done
    dod_pat = re.compile(r"\b(acceptance criteria|definition of done|success criteria|sign[- ]?off|handover|testing|deploy(?:ment)?|launch checklist)\b", re.I)
    dod_sent = _find_sentence(sentences, dod_pat)
    if dod_sent:
        add_req(
            "definition_of_done",
            "Initial completion or handover expectation mentioned",
            "unclear",
            dod_sent,
            "Clarify measurable acceptance criteria, QA sign-off, training, and post-launch support.",
        )
    else:
        dod_id = add_req(
            "definition_of_done",
            "Acceptance criteria, QA sign-off, and handover expectations are not defined",
            "missing",
            None,
            "No definition of done or post-launch support expectation was stated.",
        )
        add_q(
            "What defines a successful handover for you (e.g., deployment to your domain, test orders passed, admin walkthrough, post-launch warranty)?",
            dod_id,
            "Shared acceptance criteria prevent disputes at final delivery.",
            2,
            2,
            1,
        )

    # Suggested baseline deliverables
    add_del(
        "Discovery & Finalised Project Brief",
        "Signed-off sitemap, scope document, and resolved clarification answers.",
        goal_id,
        "suggested",
    )
    add_del(
        "UI/UX Wireframes & Design Mockups",
        "Approved desktop and mobile layouts for key screens before engineering.",
        pages_id,
        "suggested",
    )
    add_del(
        "QA Testing & Deployment Handover",
        "End-to-end functional checks, responsive verification, and live deployment.",
        None,
        "suggested",
    )

    summary = (
        f"Basic heuristic analysis of a {project_title.lower()} request. "
        f"Review the extracted items below and confirm missing scope details with the client before starting development."
    )

    return {
        "project_title": project_title,
        "project_summary": summary,
        "requirements": reqs,
        "clarification_questions": questions,
        "deliverables": deliverables,
        "brief_sections": [],
    }
