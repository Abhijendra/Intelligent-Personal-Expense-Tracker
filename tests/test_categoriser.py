from unittest.mock import MagicMock, patch, call

from app.services.categoriser import llm_categorise_transactions, is_likely_person


def _insert_txn(conn, *, txn_note="", beneficiary="TEST", withdraw=100.0, category=None):
    cur = conn.execute(
        "INSERT INTO transactions (date, beneficiary, txn_note, withdraw_amount, deposit_amount, category) "
        "VALUES ('2026-01-01', ?, ?, ?, 0.0, ?)",
        (beneficiary, txn_note, withdraw, category),
    )
    conn.commit()
    return cur.lastrowid


def _make_llm_response(text):
    msg = MagicMock()
    msg.content = text
    choice = MagicMock()
    choice.message = msg
    response = MagicMock()
    response.choices = [choice]
    return response


def test_llm_sets_valid_category(db_conn):
    txn_id = _insert_txn(db_conn, txn_note="YOU ARE PAYING FOR", beneficiary="AMAZON INDIA-AMAZON")

    with patch("app.services.categoriser.get_db", return_value=db_conn), \
         patch("app.services.categoriser.OpenAI") as mock_openai, \
         patch("app.services.categoriser.update_transaction_category") as mock_update:
        mock_openai.return_value.chat.completions.create.return_value = _make_llm_response("shopping")
        llm_categorise_transactions([txn_id])

    mock_update.assert_called_once_with(txn_id, "shopping", source="llm")


def test_llm_skips_already_categorized(db_conn):
    txn_id = _insert_txn(db_conn, txn_note="zomato order", category="food")

    with patch("app.services.categoriser.get_db", return_value=db_conn), \
         patch("app.services.categoriser.OpenAI") as mock_openai, \
         patch("app.services.categoriser.update_transaction_category") as mock_update:
        llm_categorise_transactions([txn_id])

    mock_openai.return_value.chat.completions.create.assert_not_called()
    mock_update.assert_not_called()


def test_llm_skips_credit_transactions(db_conn):
    txn_id = _insert_txn(db_conn, txn_note="salary credit", withdraw=0.0)

    with patch("app.services.categoriser.get_db", return_value=db_conn), \
         patch("app.services.categoriser.OpenAI") as mock_openai, \
         patch("app.services.categoriser.update_transaction_category") as mock_update:
        llm_categorise_transactions([txn_id])

    mock_openai.return_value.chat.completions.create.assert_not_called()
    mock_update.assert_not_called()


def test_llm_ignores_invalid_response(db_conn):
    txn_id = _insert_txn(db_conn, txn_note="mystery payment")

    with patch("app.services.categoriser.get_db", return_value=db_conn), \
         patch("app.services.categoriser.OpenAI") as mock_openai, \
         patch("app.services.categoriser.update_transaction_category") as mock_update:
        mock_openai.return_value.chat.completions.create.return_value = _make_llm_response("luxury_yachts")
        llm_categorise_transactions([txn_id])

    mock_update.assert_not_called()


def test_llm_handles_api_error(db_conn):
    txn_id = _insert_txn(db_conn, txn_note="unknown merchant")

    with patch("app.services.categoriser.get_db", return_value=db_conn), \
         patch("app.services.categoriser.OpenAI") as mock_openai, \
         patch("app.services.categoriser.update_transaction_category") as mock_update:
        mock_openai.return_value.chat.completions.create.side_effect = Exception("network error")
        llm_categorise_transactions([txn_id])  # must not raise

    mock_update.assert_not_called()


# --- is_likely_person unit tests ---

def test_is_likely_person_two_word_name():
    assert is_likely_person("RAHUL SHARMA") is True


def test_is_likely_person_cafe_paytm_hyphen():
    assert is_likely_person("RSMANI CAFE-PAYTM") is False


def test_is_likely_person_hyphen_only():
    assert is_likely_person("RIOZSTORE-EASEBUZZ") is False


def test_is_likely_person_three_word_name():
    assert is_likely_person("NAGAARJUN RAJAN KOND") is True


def test_is_likely_person_empty_string():
    assert is_likely_person("") is False


def test_is_likely_person_single_word():
    assert is_likely_person("RAHUL") is False


# --- pre-check and post-validation integration tests ---

def test_precheck_skips_without_llm_call(db_conn):
    txn_id = _insert_txn(
        db_conn,
        txn_note="PAYMENT FROM PHONE",
        beneficiary="RAHUL SHARMA",
    )

    with patch("app.services.categoriser.get_db", return_value=db_conn), \
         patch("app.services.categoriser.OpenAI") as mock_openai, \
         patch("app.services.categoriser.update_transaction_category") as mock_update:
        llm_categorise_transactions([txn_id])

    mock_openai.return_value.chat.completions.create.assert_not_called()
    mock_update.assert_not_called()


def test_postvalidation_invalid_skip_triggers_retry(db_conn):
    txn_id = _insert_txn(
        db_conn,
        txn_note="PAYMENT FROM PHONEPE",
        beneficiary="RSMANI CAFE-PAYTM",
    )

    with patch("app.services.categoriser.get_db", return_value=db_conn), \
         patch("app.services.categoriser.OpenAI") as mock_openai, \
         patch("app.services.categoriser.update_transaction_category") as mock_update:
        mock_openai.return_value.chat.completions.create.side_effect = [
            _make_llm_response("skip"),
            _make_llm_response("food"),
        ]
        llm_categorise_transactions([txn_id])

    assert mock_openai.return_value.chat.completions.create.call_count == 2
    mock_update.assert_called_once_with(txn_id, "food", source="llm")


def test_postvalidation_valid_skip_accepted(db_conn):
    txn_id = _insert_txn(
        db_conn,
        txn_note="PAYMENT FROM PHONE",
        beneficiary="RAHUL SHARMA",
    )

    with patch("app.services.categoriser.get_db", return_value=db_conn), \
         patch("app.services.categoriser.OpenAI") as mock_openai, \
         patch("app.services.categoriser.update_transaction_category") as mock_update, \
         patch("app.services.categoriser.is_likely_person", side_effect=[False, True]):
        mock_openai.return_value.chat.completions.create.return_value = _make_llm_response("skip")
        llm_categorise_transactions([txn_id])

    mock_openai.return_value.chat.completions.create.assert_called_once()
    mock_update.assert_not_called()


def test_refresh_skips_manual_rows_and_updates_others(db_conn):
    from app.services.categoriser import recategorise_all_transactions

    manual_id = _insert_txn(db_conn, txn_note="zomato order", category="travel")
    db_conn.execute("UPDATE transactions SET category_source = 'manual' WHERE id = ?", (manual_id,))
    auto_id = _insert_txn(db_conn, txn_note="zomato order", category="travel")
    db_conn.commit()

    def fake_update(txn_id, category, source="keyword"):
        db_conn.execute(
            "UPDATE transactions SET category = ?, category_source = ? WHERE id = ?",
            (category, source, txn_id),
        )

    conn_proxy = MagicMock(wraps=db_conn)  # recategorise_all closes its connection; keep ours open
    conn_proxy.close = lambda: None

    with patch("app.services.categoriser.get_db", return_value=conn_proxy), \
         patch("app.services.categoriser._load_categories", return_value={"food": ["zomato"]}), \
         patch("app.services.categoriser.update_transaction_category", side_effect=fake_update):
        updated = recategorise_all_transactions()

    cats = {r["id"]: r["category"] for r in db_conn.execute("SELECT id, category FROM transactions")}
    assert updated == 1
    assert cats[manual_id] == "travel"
    assert cats[auto_id] == "food"
