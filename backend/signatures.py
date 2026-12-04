
import hashlib
import json
import base64

from pathlib import Path
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding, utils
from cryptography.exceptions import InvalidSignature


PROJECT_FOLDER = Path(__file__).resolve().parent.parent

KEY_FOLDER = PROJECT_FOLDER / "data" / "keys"

PRIVATE_KEY_PATH = KEY_FOLDER / "private_key.pem"
PUBLIC_KEY_PATH = KEY_FOLDER / "public_key.pem"


def generate_keys():
    """Generate an RSA key pair for the prototype."""

    KEY_FOLDER.mkdir(parents=True, exist_ok=True)

    if PRIVATE_KEY_PATH.exists() and PUBLIC_KEY_PATH.exists():
        return

    if PRIVATE_KEY_PATH.exists() or PUBLIC_KEY_PATH.exists():
        raise RuntimeError("Incomplete key pair. Check existing keys.")

    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048
    )

    public_key = private_key.public_key()

    with open(PRIVATE_KEY_PATH, "xb") as file:
        file.write(
            private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption()
            )
        )

    with open(PUBLIC_KEY_PATH, "xb") as file:
        file.write(
            public_key.public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo
            )
        )

    print("RSA key pair generated successfully.")

def hash_purchase_order(order):
    """Generate a SHA-256 hash of the purchase order."""

    order_data = {
        "order_id": order["order_id"],
        "supplier_id": order["supplier_id"],
        "created_by": order["created_by"],
        "order_date": order["order_date"],
        "expected_delivery": order["expected_delivery"],
        "total_cost": order["total_cost"],
        "items": [
            {
                "supply_id": item["supply_id"],
                "quantity_ordered": item["quantity_ordered"],
                "unit_price": item["unit_price"]
            }
            for item in sorted(
                order["items"],
                key=lambda item: item["supply_id"]
            )
        ]
    }

    order_json = json.dumps(
        order_data,
        sort_keys=True,
        separators=(",", ":")
    )

    return hashlib.sha256(
        order_json.encode("utf-8")
    ).hexdigest()

def sign_order(order):
    """Digitally sign a purchase order using the RSA private key."""

    generate_keys()

    with open(PRIVATE_KEY_PATH, "rb") as file:
        private_key = serialization.load_pem_private_key(
            file.read(),
            password=None
        )

    order_hash = hash_purchase_order(order)

    signature = private_key.sign(
        bytes.fromhex(order_hash),
        padding.PSS(
            mgf=padding.MGF1(hashes.SHA256()),
            salt_length=padding.PSS.MAX_LENGTH
        ),
        utils.Prehashed(hashes.SHA256())
    )

    return {
        "order_hash": order_hash,
        "signature": base64.b64encode(
            signature
        ).decode("utf-8")
    }

def verify_signature(order, signature):
    """Verify a purchase order's digital signature."""

    with open(PUBLIC_KEY_PATH, "rb") as file:
        public_key = serialization.load_pem_public_key(
            file.read()
        )

    order_hash = hash_purchase_order(order)

    try:
        public_key.verify(
            base64.b64decode(signature, validate=True),
            bytes.fromhex(order_hash),
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.MAX_LENGTH
            ),
            utils.Prehashed(hashes.SHA256())
        )

        return True

    except (InvalidSignature, ValueError):
        return False

if __name__ == "__main__":

    from procurement import get_purchase_order_details
    from copy import deepcopy

    print("\nDIGITAL SIGNATURE TEST")
    print("----------------------")

    generate_keys()

    order = get_purchase_order_details(1)

    print("\nPurchase Order ID:", order["order_id"])
    print("Total Cost:", order["total_cost"])

    signed_order = sign_order(order)

    print("\nSHA-256 HASH")
    print(signed_order["order_hash"])

    print("\nDIGITAL SIGNATURE")
    print(signed_order["signature"])

    print("\nTEST 1: ORIGINAL PURCHASE ORDER")

    print("Signature valid:", verify_signature(
        order,
        signed_order["signature"]
    ))

    print("\nTEST 2: MODIFIED PURCHASE ORDER")

    modified_order = deepcopy(order)

    modified_order["items"][0]["quantity_ordered"] = 500

    print("Signature valid:", verify_signature(
        modified_order,
        signed_order["signature"]
    ))

    print("\nTEST 3: LEGITIMATE STATUS CHANGE")

    updated_order = deepcopy(order)
    updated_order["status"] = "Approved"

    print("Signature valid:", verify_signature(
        updated_order,
        signed_order["signature"]
    ))
