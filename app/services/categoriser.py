import logging
import re
from openai import OpenAI
from app.core.config import settings
from app.db.db import get_db, list_categories, update_transaction_category

logger = logging.getLogger("categoriser")

MISC_CATEGORY = "Miscellaneous"

# Keywords up to this length only match whole words: "RD" must not match "CARD"
SHORT_KEYWORD = 3

MERCHANT_KEYWORDS = {
    "cafe", "store", "mart", "hotel", "services", "shop", "foods",
    "kitchen", "bakery", "restaurant", "paytm", "razorpay", "easebuzz",
    "phonepe", "gpay", "upi", "pay", "pvt", "ltd", "solutions",
}


def is_likely_person(beneficiary: str) -> bool:
    if not beneficiary:
        return False
    b = beneficiary.strip()
    if re.search(r"[-./\d]", b):
        return False
    words = b.lower().split()
    # if any(w in MERCHANT_KEYWORDS for w in words):
    #     return False
    return len(words) >= 2


def _load_categories(user_id: int) -> dict[str, list[str]]:
    """The user's categories in order: name → keywords."""
    return {c["name"]: c["keywords"] for c in list_categories(user_id)}


def get_category_names(user_id: int) -> list[str]:
    """Categories the user may pick manually: their own plus Miscellaneous."""
    return [*_load_categories(user_id), MISC_CATEGORY]


def get_investment_names(user_id: int) -> list[str]:
    """The user's categories that count as investments, not spending."""
    return [c["name"] for c in list_categories(user_id) if c["type"] == "investment"]


def keyword_matches(keyword: str, text: str) -> bool:
    """Same rule as frontend/src/lib/keywords.ts: change both together."""
    keyword, text = keyword.lower(), text.lower()
    if len(keyword) > SHORT_KEYWORD:
        return keyword in text
    # No letter just before or after it, except a plural "s"
    letter = r"[^\W\d_]"
    return re.search(rf"(?<!{letter}){re.escape(keyword)}s?(?!{letter})", text) is not None


def _match_keyword(text: str, categories: dict) -> str | None:
    if not text:
        return None
    for category, keywords in categories.items():
        if any(keyword_matches(keyword, text) for keyword in keywords):
            return category
    return None


def _find_category(txn: dict, categories: dict) -> str | None:
    return _match_keyword(txn["txn_note"], categories) or _match_keyword(txn["beneficiary"], categories)


def llm_categorise_transactions(user_id: int, txn_ids: list[int]) -> None:
    if not txn_ids:
        return

    categories = _load_categories(user_id)
    allowed = list(categories.keys())
    allowed_lower = {c.lower(): c for c in allowed}
    category_lines = "\n".join(f"- {c}" for c in allowed)

    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, txn_note, beneficiary, withdraw_amount FROM transactions "
            "WHERE user_id = %s AND id = ANY(%s) AND category IS NULL AND withdraw_amount > 0 "
            "ORDER BY id",
            (user_id, txn_ids),
        ).fetchall()

    if not rows:
        return

    api_key = settings.OPENAI_API_KEY.get_secret_value() if settings.OPENAI_API_KEY else None
    client = OpenAI(api_key=api_key)

    for row in rows:
        if (row["txn_note"].strip().upper() == "PAYMENT FROM PHONE"
                and is_likely_person(row["beneficiary"])):
            logger.info("Pre-check skip: %s | %s", row["txn_note"], row["beneficiary"])
            continue

        prompt = (
            "You are a transaction categorization assistant.\n\n"

            f"Available categories, one per line:\n{category_lines}\n\n"

            "RULE — return \"SKIP\" ONLY when ALL of the following are strictly true:\n"
            "  1. Transaction Note is EXACTLY \"PAYMENT FROM PHONE\" (no other variation counts)\n"
            "  2. Beneficiary is a plain human name with:\n"
            "     - no business words (CAFE, STORE, MART, HOTEL, SERVICES, SHOP, etc.)\n"
            
            "If ANY condition above is not met, you MUST return a category from the list — never SKIP.\n\n"

            "Positive example → SKIP:\n"
            "  Note: \"PAYMENT FROM PHONE\"  |  Beneficiary: \"RAHUL SHARMA\"\n\n"
            "  Note: \"PAYMENT FROM PHONE\"    |  Beneficiary: \"NAGAARJUN RAJAN KOND\"\n\n"
            "  Note: \"PAYMENT FROM PHONE\"    |  Beneficiary: \"GOLAM MOSTAFA MONDAL-7407126299\"\n\n"

            "Negative examples → NOT SKIP:\n"
            "  Note: \"PAYMENT FROM PHONE\"  |  Beneficiary: \"RSMANI CAFE-PAYTM\"     → food\n"
            "  Note: \"PAY\"                   |  Beneficiary: \"RIOZSTORE-EASEBUZZ\"    → shopping\n"
            "  Note: \"COCA COLA\"             |  Beneficiary: \"ANKIT PRASHANT THAKU-Q087497859\" -> food\n"

            "Return exactly one category name, written as in the list, OR \"SKIP\".\n"
            "No explanation. No punctuation. No extra text.\n\n"

            f"Transaction Note: \"{row['txn_note']}\"\n"
            f"Beneficiary: \"{row['beneficiary']}\""
        )

        try:
            response = client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
                max_tokens=20,
            )
            result = response.choices[0].message.content.strip().lower()
            logger.info("Input: %s | %s | %s -> %s", row["txn_note"], row["beneficiary"], row["withdraw_amount"], result)

            if result == "skip":
                note_matches = row["txn_note"].strip().upper() == "PAYMENT FROM PHONE"
                person_matches = is_likely_person(row["beneficiary"])
                if note_matches and person_matches:
                    continue
                retry_prompt = prompt + "\n\nIMPORTANT: Do NOT return SKIP. Return a category."
                try:
                    retry_resp = client.chat.completions.create(
                        model=settings.OPENAI_MODEL,
                        messages=[{"role": "user", "content": retry_prompt}],
                        temperature=0,
                        max_tokens=20,
                    )
                    result = retry_resp.choices[0].message.content.strip().lower()
                except Exception as e:
                    logger.error("LLM retry failed for txn %s: %s", row["id"], e)
                    continue

            canonical = allowed_lower.get(result)
            if canonical is None:
                continue

            update_transaction_category(user_id, row["id"], canonical, source="llm")
        except Exception as e:
            logger.error("LLM categorization failed for txn %s: %s", row["id"], e)


def recategorise_all_transactions(user_id: int) -> int:
    """Re-run keyword matching on the user's rows, except ones set manually.

    Rows sorted by a keyword that no longer matches become uncategorised.
    Returns how many rows changed category.
    """
    categories = _load_categories(user_id)
    changes, moved = [], 0
    with get_db() as conn:
        # IS DISTINCT FROM also matches rows where category_source is NULL
        rows = conn.execute(
            "SELECT id, txn_note, beneficiary, category, category_source FROM transactions "
            "WHERE user_id = %s AND withdraw_amount > 0 "
            "AND category_source IS DISTINCT FROM 'manual'",
            (user_id,),
        ).fetchall()
        for row in rows:
            category = _find_category(row, categories)
            is_old = row["category_source"] is None  # saved before sources were recorded
            if category and (category != row["category"] or is_old):
                changes.append((category, "keyword", row["id"]))
                moved += category != row["category"]
            elif category is None and row["category_source"] == "keyword":
                changes.append((None, None, row["id"]))
                moved += 1
        # Checked again here, in case the user has just set one of them manually
        conn.cursor().executemany(
            "UPDATE transactions SET category = %s, category_source = %s "
            "WHERE id = %s AND category_source IS DISTINCT FROM 'manual'",
            changes,
        )
    return moved


def categorise_transactions(user_id: int, txn_ids: list[int]) -> None:
    if not txn_ids:
        return
    categories = _load_categories(user_id)
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, txn_note, beneficiary, withdraw_amount "
            "FROM transactions WHERE user_id = %s AND id = ANY(%s)",
            (user_id, txn_ids),
        ).fetchall()

    for row in rows:
        if row["withdraw_amount"] == 0:
            continue
        category = _find_category(row, categories)
        if category:
            update_transaction_category(user_id, row["id"], category)

    llm_categorise_transactions(user_id, txn_ids)
