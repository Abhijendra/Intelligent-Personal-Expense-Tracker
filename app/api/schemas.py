"""Shapes of the JSON the API sends and receives.

frontend/src/api/types.ts mirrors these models: change both together.
"""
from typing import Literal

from pydantic import BaseModel

# Payments in an investment category are not counted as spending
CategoryType = Literal["spending", "investment"]


class LoginRequest(BaseModel):
    email: str = ""
    password: str = ""


class SignupRequest(BaseModel):
    name: str = ""
    email: str = ""
    password: str = ""


class User(BaseModel):
    name: str
    email: str
    initials: str


class Stats(BaseModel):
    total_spent: str
    transaction_count: int
    top_category: str


class Transaction(BaseModel):
    id: int
    date: str
    beneficiary: str
    txn_note: str
    category: str
    is_editable: bool
    is_manual: bool
    amount: str
    withdrawn: float
    deposited: float


class CategoryTotal(BaseModel):
    name: str
    amount: str
    value: float
    pct: int
    is_misc: bool


class MonthTotal(BaseModel):
    month: str
    value: float


class Upload(BaseModel):
    id: int
    filename: str
    uploaded_at: str
    rows_inserted: int
    rows_skipped: int


class Dashboard(BaseModel):
    stats: Stats
    transactions: list[Transaction]
    categories: list[CategoryTotal]
    monthly: list[MonthTotal]
    category_options: list[str]
    investment_categories: list[str]
    uploads: list[Upload]


class UploadResult(BaseModel):
    message: str
    inserted: int
    skipped: int


class RefreshResult(BaseModel):
    status: str
    updated: int


class CategoryChange(BaseModel):
    category: str


class CategoryResult(BaseModel):
    status: str
    category: str
    is_manual: bool


class Category(BaseModel):
    id: int
    name: str
    keywords: list[str]
    type: CategoryType


class CategoryInput(BaseModel):
    id: int | None = None  # None for a new category
    name: str
    keywords: list[str] = []
    type: CategoryType


class DeletedCategory(BaseModel):
    id: int
    move_to: str | None = None  # where its transactions go; None makes them uncategorised


class CategoriesSaved(BaseModel):
    categories: list[Category]
    updated: int  # transactions that changed category when sorted again


class CategoriesUpdate(BaseModel):
    categories: list[CategoryInput]  # the whole list, in order
    deleted: list[DeletedCategory] = []
