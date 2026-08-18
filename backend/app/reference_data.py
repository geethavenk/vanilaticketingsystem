"""Reference data every install needs.

Not demo data. Without categories a customer cannot raise a ticket, and
without teams an admin cannot route one — so this is inserted by a migration
(0002) in every environment, unlike app/seed.py which creates demo users with
known passwords and runs locally only.

Defined here so the migration and the tests agree by construction rather than
by two lists that drift apart.
"""

CATEGORIES = [
    "Order issue",
    "Payment",
    "Delivery / shipping",
    "Returns & refunds",
    "Account",
    "Product question",
    "Other",
]

TEAMS = ["Orders", "Payments", "Logistics", "Returns", "Support"]
