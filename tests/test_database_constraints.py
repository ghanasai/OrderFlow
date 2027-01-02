from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core.database import engine
from app.models import Customer, Inventory, Order, Payment, Product


@pytest.fixture
def db_connection():
    if engine.url.database != "orderflow_test":
        pytest.skip("Run database tests using orderflow_test")

    with engine.connect() as connection:
        transaction = connection.begin()

        try:
            assert connection.scalar(
                text("SELECT current_database()")
            ) == "orderflow_test"

            yield connection
        finally:
            transaction.rollback()


def create_customer(connection):
    return connection.execute(
        Customer.__table__.insert()
        .values(
            name="Test Customer",
            email=f"{uuid4().hex}@example.com"
        )
        .returning(Customer.__table__.c.id)
    ).scalar_one()


def create_product(connection):
    return connection.execute(
        Product.__table__.insert()
        .values(
            sku=f"TEST-{uuid4().hex}",
            name="Test Product",
            price=Decimal("1500.00")
        )
        .returning(Product.__table__.c.id)
    ).scalar_one()


def create_order(connection):
    customer_id = create_customer(connection)

    return connection.execute(
        Order.__table__.insert()
        .values(
            customer_id=customer_id,
            total_amount=Decimal("1500.00")
        )
        .returning(Order.__table__.c.id)
    ).scalar_one()


def test_duplicate_customer_email(db_connection):
    email = f"{uuid4().hex}@example.com"

    db_connection.execute(
        Customer.__table__.insert().values(
            name="Customer One",
            email=email
        )
    )

    with pytest.raises(IntegrityError) as error:
        db_connection.execute(
            Customer.__table__.insert().values(
                name="Customer Two",
                email=email
            )
        )

    assert error.value.orig.sqlstate == "23505"


def test_negative_inventory_rejected(db_connection):
    product_id = create_product(db_connection)

    with pytest.raises(IntegrityError) as error:
        db_connection.execute(
            Inventory.__table__.insert().values(
                product_id=product_id,
                available_quantity=-5,
                reserved_quantity=0
            )
        )

    assert error.value.orig.sqlstate == "23514"


def test_invalid_product_foreign_key(db_connection):
    with pytest.raises(IntegrityError) as error:
        db_connection.execute(
            Inventory.__table__.insert().values(
                product_id=-1,
                available_quantity=10
            )
        )

    assert error.value.orig.sqlstate == "23503"


def test_duplicate_payment_idempotency_key(db_connection):
    order_id = create_order(db_connection)

    payment_data = {
        "order_id": order_id,
        "idempotency_key": "TEST-PAY-001",
        "amount": Decimal("1500.00"),
        "status": "PENDING",
    }

    db_connection.execute(
        Payment.__table__.insert().values(**payment_data)
    )

    with pytest.raises(IntegrityError) as error:
        db_connection.execute(
            Payment.__table__.insert().values(**payment_data)
        )

    assert error.value.orig.sqlstate == "23505"
    assert (
        error.value.orig.diag.constraint_name
        == "uq_payments_order_idempotency"
    )


def test_multiple_successful_payments_rejected(db_connection):
    order_id = create_order(db_connection)

    db_connection.execute(
        Payment.__table__.insert().values(
            order_id=order_id,
            idempotency_key="TEST-PAY-001",
            amount=Decimal("1500.00"),
            status="SUCCEEDED"
        )
    )

    with pytest.raises(IntegrityError) as error:
        db_connection.execute(
            Payment.__table__.insert().values(
                order_id=order_id,
                idempotency_key="TEST-PAY-002",
                amount=Decimal("1500.00"),
                status="SUCCEEDED"
            )
        )

    assert error.value.orig.sqlstate == "23505"
    assert (
        error.value.orig.diag.constraint_name
        == "uq_payments_one_success_per_order"
    )
