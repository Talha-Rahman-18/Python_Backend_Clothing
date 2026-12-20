
from google import genai
from google.genai import types

import os
import json
import re


from dotenv import load_dotenv

from app.agent.prompts import SYSTEM_PROMPT
from app.agent.tools.product_tools import search_products
from app.agent.tools.cart_tool import (get_cart,add_to_cart,remove_cart_item)
from app.agent.tools.order_tool import (
    place_order,
    get_my_orders,
    get_order_details,
    cancel_order
)
from app.agent.conversation_service import (
    get_conversation,
    save_conversation_messages,
    update_conversation_summary
)


load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
model_name = os.getenv("GEMINI_MODEL")

client = genai.Client(api_key=api_key)



RECENT_TURNS = 10
SUMMARIZE_AFTER_TURNS = 20


def group_conversation_turns(contents: list) -> list[list]:
    """
    Group messages into complete turns.

    A turn starts with a user message and includes all
    corresponding model and tool messages until the next
    user message.
    """
    turns = []
    current_turn = []

    for content in contents:
        if content.role == "user" and current_turn:
            turns.append(current_turn)
            current_turn = []

        current_turn.append(content)

    if current_turn:
        turns.append(current_turn)

    return turns


def serialize_contents(contents: list) -> list[dict]:
    return [
        item.model_dump(mode="json", exclude_none=True)
        for item in contents
    ]


def contents_to_text(contents: list) -> str:
    """
    Convert structured Gemini content into readable text
    for the summarization request.
    """
    output = []

    for content in contents:
        role = content.role or "unknown"

        for part in content.parts or []:
            if part.text:
                output.append(f"{role}: {part.text}")

            elif part.function_call:
                call = part.function_call
                output.append(
                    f"Tool call: {call.name} "
                    f"Arguments: {json.dumps(dict(call.args or {}), default=str)}"
                )

            elif part.function_response:
                response = part.function_response
                output.append(
                    f"Tool result: {response.name} "
                    f"{json.dumps(response.response, default=str)}"
                )

    return "\n".join(output)


# summarize 

async def summarize_old_messages(
    conversation: dict,
    user_id: str,
    conversation_id: str,
    archived_contents: list,
    summary_through: int
) -> str:

    old_summary = conversation.get("summary", "")

    old_messages_text = contents_to_text(archived_contents)

    prompt = f"""
You are summarizing an online clothing store customer conversation.

Your task is to preserve useful context for future conversations.

Keep:
- Products the customer searched for or discussed.
- Product IDs when useful.
- Customer preferences explicitly stated.
- Important shopping decisions.
- Cart actions and their confirmed outcomes.
- Unresolved questions or pending actions.

Do not invent information.
Do not assume a preference from a single search.
Do not include unnecessary greetings or repetitive conversation.

Previous summary:
{old_summary or "No previous summary."}

New conversation messages:
{old_messages_text}

Create an updated, concise summary.
"""

    response = await client.aio.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0
        )
    )

    new_summary = response.text

    if not new_summary:
        raise RuntimeError("AI could not generate conversation summary")

    await update_conversation_summary(
        conversation_id=conversation_id,
        user_id=user_id,
        summary=new_summary,
        summary_through=summary_through
    )

    return new_summary


# all tool declaration 
search_products_declaration = types.FunctionDeclaration(
    name="search_products",
    description=(
         "Search the published product catalog. "
    "You MUST call this function whenever the user asks whether "
    "a product is available, whether the store has a particular item, "
    "or asks about product stock or available options. "
    "This includes natural questions such as: "
    "'Do you have panjabi?', "
    "'Do you sell pants?', "
    "'Is a black shirt available?', "
    "'What colors of panjabi do you have?', "
    "'Show me available products', "
    "'I'm looking for a blue shirt'. "
    "Also use this function when the user asks to search, find, browse, "
    "show, or recommend products. "
    "Never answer product availability questions from memory. "
    "Always search the actual catalog first."
    ),
    parameters_json_schema={
        "type": "object",
        "properties": {
            "pName": {
                "type": "string",
                "description": "Product name or keywords."
            },
            "category": {
                "type": "string",
                "description": "Product category."
            },
            "subCategory": {
                "type": "string",
                "description": "Product subcategory."
            },
            "gender": {
                "type": "string",
                "description": "Product gender."
            },
            "color": {
                "type": "string",
                "description": "Product color."
            },
            "min_price": {
                "type": "number",
                "description": "Minimum product price."
            },
            "max_price": {
                "type": "number",
                "description": "Maximum product price."
            },
            "sort_by": {
                "type": "string",
                "enum": ["pName", "price", "stock"]
            },
            "sort_order": {
                "type": "string",
                "enum": ["asc", "desc"]
            }
        },
        "required": []
    }
)


get_cart_declaration = types.FunctionDeclaration(
    name="get_cart",
    description=(
        "Retrieve the currently authenticated customer's "
        "shopping cart, including products, sizes, colors, "
        "quantities and total price. Use when the customer "
        "asks to view or check their cart."
    ),
    parameters_json_schema={
        "type": "object",
        "properties": {},
        "required": []
    }
)


add_to_cart_declaration = types.FunctionDeclaration(
    name="add_to_cart",
    description=(
        "Add a product to the authenticated customer's shopping cart. "
        "Use this only when the customer explicitly wants to add a product. "
        "The productId must come from actual product search results. "
        "Do not guess product IDs, sizes, or colors. "
        "Ask the customer for missing required information."
    ),
    parameters_json_schema={
        "type": "object",
        "properties": {
            "productId": {
                "type": "string",
                "description": "The actual MongoDB product ID from search results."
            },
            "quantity": {
                "type": "integer",
                "minimum": 1,
                "description": "Quantity to add. Defaults to 1."
            },
            "size": {
                "type": "string",
                "enum": ["S", "M", "L", "XL", "XXL"]
            },
            "color": {
                "type": "string",
                "description": "The selected product color."
            }
        },
        "required": ["productId", "size", "color"]
    }
)


remove_cart_item_declaration = types.FunctionDeclaration(
    name="remove_cart_item",
    description=(
        "Remove a specific product item from the authenticated "
        "customer's shopping cart. Use this when the customer "
        "explicitly asks to remove, delete, or take an item out "
        "of their cart. The item_id must come from the actual "
        "get_cart result. Never guess or invent an item ID."
    ),
    parameters_json_schema={
        "type": "object",
        "properties": {
            "item_id": {
                "type": "string",
                "description": (
                    "The exact cart item ID returned by get_cart."
                )
            }
        },
        "required": ["item_id"]
    }
)


place_order_declaration = types.FunctionDeclaration(
    name="place_order",
    description=(
        "Place a COD order for the authenticated customer. "
        "Use this only when the customer explicitly confirms "
        "that they want to place the order. "
        "The order must contain an items array. "
        "Each item must include productId, quantity, size and color. "
        "Also require the customer's complete shippingAddress. "
        "Never invent product IDs or shipping information. "
        "Only use actual product IDs from product search results "
        "or verified cart information."
    ),
    parameters_json_schema={
        "type": "object",
        "properties": {
            "items": {
                "type": "array",
                "description": "All products the customer wants to order.",
                "items": {
                    "type": "object",
                    "properties": {
                        "productId": {
                            "type": "string"
                        },
                        "quantity": {
                            "type": "integer",
                            "minimum": 1
                        },
                        "size": {
                            "type": "string",
                            "enum": ["S", "M", "L", "XL", "XXL"]
                        },
                        "color": {
                            "type": "string"
                        }
                    },
                    "required": [
                        "productId",
                        "quantity",
                        "size",
                        "color"
                    ]
                }
            },
            "shippingAddress": {
                "type": "object",
                "properties": {
                    "fullName": {
                        "type": "string"
                    },
                    "phone": {
                        "type": "string"
                    },
                    "address": {
                        "type": "string"
                    }
                },
                "required": [
                    "fullName",
                    "phone",
                    "address"
                ]
            }
        },
        "required": [
            "items",
            "shippingAddress"
        ]
    }
)


get_my_orders_declaration = types.FunctionDeclaration(
    name="get_my_orders",
    description=(
        "Retrieve all orders belonging to the currently "
        "authenticated customer. Use when the customer asks "
        "to see, check or track their orders."
    ),
    parameters_json_schema={
        "type": "object",
        "properties": {},
        "required": []
    }
)


get_order_details_declaration = types.FunctionDeclaration(
    name="get_order_details",
    description=(
        "Retrieve the complete details of one specific order "
        "belonging to the authenticated customer. "
        "Use the actual order ID from get_my_orders or "
        "other verified order information. Never guess an order ID."
    ),
    parameters_json_schema={
        "type": "object",
        "properties": {
            "order_id": {
                "type": "string",
                "description": "The exact order ID."
            }
        },
        "required": ["order_id"]
    }
)


cancel_order_declaration = types.FunctionDeclaration(
    name="cancel_order",
    description=(
        "Cancel a specific order belonging to the authenticated "
        "customer. Use only when the customer explicitly requests "
        "cancellation. The order_id must come from verified order "
        "information. Never guess an order ID. "
        "The backend determines whether the order is eligible "
        "for cancellation."
    ),
    parameters_json_schema={
        "type": "object",
        "properties": {
            "order_id": {
                "type": "string",
                "description": "The exact order ID to cancel."
            }
        },
        "required": ["order_id"]
    }
)



# all tool available to AI 
AVAILABLE_TOOLS = {
    "search_products": search_products,
    "get_cart":get_cart,
    "add_to_cart":add_to_cart,
    "remove_cart_item":remove_cart_item,

    "place_order": place_order,
    "get_my_orders": get_my_orders,
    "get_order_details": get_order_details,
    "cancel_order": cancel_order
}

# Tools that require authenticated customer context.
USER_CONTEXT_TOOLS = {
    "add_to_cart",
    "get_cart",
    "update_cart_quantity",
    "remove_cart_item",

    "place_order",
    "get_my_orders",
    "get_order_details",
    "cancel_order"
}

# assign tool to ai 
product_tool = types.Tool(
    function_declarations=[
        search_products_declaration,
        get_cart_declaration,
        add_to_cart_declaration,
        remove_cart_item_declaration,

        place_order_declaration,
        get_my_orders_declaration,
        get_order_details_declaration,
        cancel_order_declaration
    ]
)



def build_ui_response(tool_name: str, tool_result: dict):
    if tool_name == "search_products":
        return {
            "type": "product_list",
            "data": {
                "success": tool_result.get("success", False),
                "found": tool_result.get("found", False),
                "total": tool_result.get("total", 0),
                "message": tool_result.get("message"),
                "products": tool_result.get("products", [])
            }
        }

    return {
        "type": "text",
        "data": None
    }



def is_meaningless_message(message: str) -> bool:

    normalized = re.sub(r"\s+", "", message)

    if len(normalized) >= 20:
        unique_chars = set(normalized)

        if len(unique_chars) <= 2:
            return True

    return False

# ----------------------
# ----------------------
# AI MAIN RESPONSE 
# ----------------------
# ----------------------

async def generate_response(
        message: str, user_id: str,
          conversation_id: str
          ) -> dict:

    if is_meaningless_message(message):
        return {
        "reply": "Please enter a meaningful shopping-related question.",
        "ui": None
    }

    # STEP 1: Load the customer's conversation

    conversation = await get_conversation(
        conversation_id,
        user_id
    )

    if not conversation:
        raise ValueError("Conversation not found")

    # contents previously stored 
    stored_contents = conversation.get("contents", [])

    history = [
        types.Content.model_validate(item)
        for item in stored_contents
    ]

    # STEP 2: Group messages into complete turns

    turns = group_conversation_turns(history)

    summary = conversation.get("summary", "")
    summary_through = conversation.get("summaryThrough", 0)

    # STEP 3: Summarize older turns when history exceeds 20 turns

    if len(turns) > SUMMARIZE_AFTER_TURNS:

        # Preserve the latest 10 complete turns.
        archived_turns = turns[:-RECENT_TURNS]

        # Number of original content entries to archive.
        cutoff = sum(len(turn) for turn in archived_turns)

        # Only summarize messages not already included
        # in the previous summary.
        if cutoff > summary_through:

            new_archived_contents = history[
                summary_through:cutoff
            ]

            summary = await summarize_old_messages(
                conversation=conversation,
                user_id=user_id,
                conversation_id=conversation_id,
                archived_contents=new_archived_contents,
                summary_through=cutoff
            )

            summary_through = cutoff

    # STEP 4: Prepare limited context for Gemini

    recent_history = history[summary_through:]

    system_instruction = SYSTEM_PROMPT

    if summary:
        system_instruction += f"""

PREVIOUS CONVERSATION SUMMARY:

The following is a summary of older messages in this
customer's conversation. Use it as background context.

{summary}

Do not treat the summary as proof of current product
availability or stock. Verify current product information
using the appropriate tools.
"""

    # STEP 5: Create the new user message

    user_content = types.Content(
        role="user",
        parts=[
            types.Part.from_text(text=message)
        ]
    )

    # Store only the new messages in this list.
    new_messages = [user_content]

    # Gemini receives summary through system_instruction
    # and only the unsummarized recent history.
    gemini_contents = recent_history + new_messages

    # STEP 6: Ask Gemini

    ui_response = {
        "type": "text",
        "data": None
    }

    response = await client.aio.models.generate_content(
        model=model_name,
        contents=gemini_contents,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=[product_tool],
            tool_config=types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(
                    mode="AUTO"
                )
            ),
            temperature=0
        )
    )

    # STEP 7: Check candidate availability

    if not response.candidates or not response.candidates[0].content:
        raise RuntimeError("Gemini returned no candidate content")

    model_content = response.candidates[0].content
    new_messages.append(model_content)

    function_calls = response.function_calls or []

    # STEP 8: No tool call

    if not function_calls:

        await save_conversation_messages(
            conversation_id,
            user_id,
            serialize_contents(new_messages)
        )

        return {
    "reply": response.text or "How can I help you?",
    "ui": ui_response
}

    # STEP 9: Execute requested tools

    function_response_parts = []

    for function_call in function_calls:

        function_name = function_call.name
        arguments = dict(function_call.args or {})

        tool_function = AVAILABLE_TOOLS.get(function_name)

        if tool_function is None:

            result = {
                "error": "Requested tool is not available."
            }

        else:
            try:

                if "user_id" in arguments:
                    raise ValueError(
                        "User ID cannot be supplied by Gemini."
                    )

                if function_name in USER_CONTEXT_TOOLS:

                    result = await tool_function(
                        **arguments,
                        user_id=user_id
                    )

                else:
                    result = await tool_function(**arguments)
                    if function_name == "search_products":
                        ui_response=build_ui_response(
                            function_name,
                            result
                                )
                    
                                    
                    
            

            except Exception as error:

                # Keep actual backend error available to Gemini.
                # Do not expose sensitive internal exception details.
                from fastapi import HTTPException

                if isinstance(error, HTTPException):
                    result = {
                        "error": str(error.detail)
                    }
                else:
                    result = {
                        "error": "Tool execution failed."
                    }

        function_response_parts.append(
            types.Part.from_function_response(
                name=function_name,
                response={
                    "result": result
                }
            )
        )

    # STEP 10: Preserve the tool response

    tool_content = types.Content(
        role="tool",
        parts=function_response_parts
    )

    new_messages.append(tool_content)


   
    # STEP 11: Send complete current turn back to Gemini

    final_response = await client.aio.models.generate_content(
        model=model_name,
        contents=gemini_contents + new_messages[1:],
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=[product_tool],
            temperature=0
        )
    )

    if not final_response.candidates or not final_response.candidates[0].content:
        raise RuntimeError("Gemini returned no final candidate content")

    final_model_content = final_response.candidates[0].content
    new_messages.append(final_model_content)

    # STEP 12: Save the complete new interaction

    await save_conversation_messages(
        conversation_id,
        user_id,
        serialize_contents(new_messages)
    )

    return {
    "reply": final_response.text or "Please try again for better result!",
    "ui": ui_response
}
