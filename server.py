from typing import Annotated

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field
import os 


# In-memory database
INVENTORY: dict[str, dict] = {
    "laptop": {"stock": 12, "price": 1200.0, "location": "nazimabad"},
    "mouse": {"stock": 45, "price": 25.0, "location": "Johar"},
    "keyboard": {"stock": 3, "price": 75.0, "location": "Malir"},
}


class ItemOutput(BaseModel):
    item_name: str
    stock: int
    price: float
    location: str
    message: str


# ==============================================================================
# 1. TOOLS (C, U, D -> Create, Update, Delete actions)
# ==============================================================================

mcp = FastMCP(name="Stockroom CRUD MCP")


@mcp.tool(
    name="create_item",
    title="Create a new item",
    description="Add a new item to the stockroom inventory.",
    annotations=ToolAnnotations(readOnlyHint=False, idempotentHint=False),
)
async def create_item(
    item_name: Annotated[str, Field(min_length=1, description="Item name, e.g. monitor")],
    stock: Annotated[int, Field(ge=0, description="Starting quantity")],
    price: Annotated[float, Field(gt=0, description="Price per unit")],
    location: Annotated[str, Field(description="Aisle location, e.g. Aisle 3")],
) -> ItemOutput:
    key = item_name.lower()
    if key in INVENTORY:
        raise ValueError(f"Item '{item_name}' already exists. Use update_item instead.")

    INVENTORY[key] = {"stock": stock, "price": price, "location": location}
    return ItemOutput(
        item_name=key,
        stock=stock,
        price=price,
        location=location,
        message=f"'{key}' added to inventory.",
    )


@mcp.tool(
    name="update_item",
    title="Update existing item",
    description="Update stock or price of an existing item in the inventory.",
    annotations=ToolAnnotations(readOnlyHint=False, idempotentHint=True),
)
async def update_item(
    item_name: Annotated[str, Field(min_length=1, description="Existing item name")],
    stock: Annotated[int | None, Field(default=None, ge=0, description="New stock quantity")] = None,
    price: Annotated[float | None, Field(default=None, gt=0, description="New price")] = None,
) -> ItemOutput:
    key = item_name.lower()
    if key not in INVENTORY:
        raise ValueError(f"Item '{item_name}' not found.")

    if stock is not None:
        INVENTORY[key]["stock"] = stock
    if price is not None:
        INVENTORY[key]["price"] = price

    data = INVENTORY[key]
    return ItemOutput(
        item_name=key,
        stock=data["stock"],
        price=data["price"],
        location=data["location"],
        message=f"'{key}' updated successfully.",
    )


@mcp.tool(
    name="delete_item",
    title="Delete an item",
    description="Remove an item from the stockroom inventory.",
    annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True),
)
async def delete_item(
    item_name: Annotated[str, Field(min_length=1, description="Item name to delete")],
) -> dict:
    key = item_name.lower()
    if key not in INVENTORY:
        raise ValueError(f"Item '{item_name}' not found.")

    removed = INVENTORY.pop(key)
    return {"deleted": key, "previous_data": removed, "message": f"'{key}' deleted."}


# ==============================================================================
# 2. RESOURCES (R -> Read-only data / context)
# ==============================================================================
@mcp.resource(
    uri="stockroom://inventory",
    name="All Inventory",
    description="Read the complete list of all items currently in stockroom.",
    mime_type="application/json",
)
def read_all_inventory() -> dict:
    return {"total_items": len(INVENTORY), "items": INVENTORY}


@mcp.resource(
    uri="stockroom://items/{item_name}",
    name="Single Item",
    description="Read details of one specific item by name.",
    mime_type="application/json",
)
def read_single_item(item_name: str) -> dict:
    key = item_name.lower()
    if key not in INVENTORY:
        return {"error": f"Item '{item_name}' not found."}
    return {"item_name": key, **INVENTORY[key]}


# ==============================================================================
# 3. PROMPTS (Reusable prompt templates)
# ==============================================================================
@mcp.prompt(
    name="low_stock_report",
    description="Ask the AI to check inventory and report items below a threshold.",
)
def low_stock_report(threshold: int = 5) -> str:
    return (
        f"Read the resource 'stockroom://inventory' and list all items "
        f"whose stock is less than {threshold}. Suggest which items need restocking."
    )


@mcp.prompt(
    name="restock_plan",
    description="Generate a prompt to update stock for a specific item.",
)
def restock_plan(item_name: str, add_quantity: int = 20) -> str:
    return (
        f"First read 'stockroom://items/{item_name}' to see the current stock. "
        f"Then call 'update_item' to increase the stock by {add_quantity}."
    )


# if __name__ == "__main__":
#     mcp.run(transport="stdio")

# import os

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    mcp.run(transport="http", host="0.0.0.0", port=port)