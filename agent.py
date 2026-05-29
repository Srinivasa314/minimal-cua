import mss
import pyautogui
import anthropic
import base64
import io
import sys
import time
import json
from PIL import Image
from pydantic import BaseModel, Field, ValidationError
from typing import Literal, Union

class Click(BaseModel):
    type: Literal["click"]
    x: int = Field(ge=0)
    y: int = Field(ge=0)

class Type(BaseModel):
    type: Literal["type"]
    text: str
      
class Scroll(BaseModel):
    type: Literal["scroll"]
    direction: Literal["up", "down"]

class Done(BaseModel):
    type: Literal["done"]

class Response(BaseModel):
    plan: str
    command: Union[Click, Type, Scroll, Done] = Field(discriminator="type")

def screenshot():
    with mss.mss() as sct:
        shot = sct.grab(sct.monitors[0])
        img = Image.frombytes('RGB', shot.size, shot.bgra, 'raw', 'BGRX')
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return base64.b64encode(buf.getvalue()).decode(), img.size

SYSTEM = """
You control a computer. Make a plan, then execute it step by step.
Screen size is {w}x{h} pixels. In your plan, describe what you see on screen and your next action (previous screenshots are not retained).
Actions available:
- click: click at coordinates — {{"type": "click", "x": 500, "y": 300}}
- type: type text — {{"type": "type", "text": "hello"}}
- scroll: scroll up or down — {{"type": "scroll", "direction": "down"}}
- done: task complete — {{"type": "done"}}
Respond with JSON: {{"plan": "your current plan", "command": <action>}}
"""

def run(task):
    client = anthropic.Anthropic()
    messages = []
    step = 0
    need_screenshot = True
    img_b64, w, h = None, 0, 0
    
    while step < 50:
        if need_screenshot:
            img_b64, (w, h) = screenshot()
            messages.append({"role": "user", "content": [
                {"type": "image", 
                 "source": {"type": "base64", "media_type": "image/png", "data": img_b64}},
                {"type": "text", "text": f"Task: {task}" if step == 0 else "Continue."}
            ]})
        
        msgs_to_send = []
        for i, m in enumerate(messages):
            if m["role"] == "user" and i < len(messages) - 1 and isinstance(m["content"], list):
                m = {"role": "user", "content": [c for c in m["content"] if c.get("type") != "image"]}
            msgs_to_send.append(m)
        
        resp = client.messages.create(
            model="claude-opus-4-5-20251101", max_tokens=1024,
            system=SYSTEM.format(w=w, h=h), messages=msgs_to_send
        )
        
        text_blocks = [b.text for b in resp.content if hasattr(b, 'text')]
        if not text_blocks:
            print("  -> No text in response")
            messages.append({"role": "user", "content": "Error: No text response. Please respond with JSON."})
            need_screenshot = False
            continue
         
        reply = "".join(text_blocks).strip()
        messages.append({"role": "assistant", "content": reply})
        print(f"\n[{step+1}] {reply}")
        
        try:
            data = json.loads(reply)
            response = Response(**data)
            cmd = response.command
            if isinstance(cmd, Click) and (cmd.x >= w or cmd.y >= h):
                raise ValueError(f"Coordinates ({cmd.x}, {cmd.y}) out of bounds. Valid: x=0-{w-1}, y=0-{h-1}")
        except (json.JSONDecodeError, ValidationError, ValueError) as e:
            print(f"  -> Error: {e}")
            messages.append({"role": "user", "content": f"Error: {e}. Please fix and respond with valid JSON."})
            need_screenshot = False
            continue
        
        need_screenshot = True
        step += 1
        
        if isinstance(cmd, Click):
            pyautogui.click(cmd.x, cmd.y)
            print(f"  -> click({cmd.x}, {cmd.y})")
        elif isinstance(cmd, Type):
            pyautogui.write(cmd.text, interval=0.02)
            print(f"  -> type({cmd.text})")
        elif isinstance(cmd, Scroll):
            pyautogui.scroll(-5 if cmd.direction == "down" else 5)
            print(f"  -> scroll({cmd.direction})")
        elif isinstance(cmd, Done):
            print("Done!")
            break
        
        time.sleep(1)

if __name__ == '__main__':
    run(sys.argv[1]) if len(sys.argv) > 1 else print("Usage: python agent.py 'task'")