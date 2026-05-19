import json
import asyncio
import aiohttp
from pydantic import BaseModel
from typing import Dict, Any

# 如果用 DeepSeek
api_key = "sk-cdd1f7d036454ec7bd1a95818bfc3268"
url = "https://api.deepseek.com/v1/chat/completions"
MODEL_NAME = "deepseek-chat"

# 如果用阿里云 DashScope，改为下面两行并注释掉上面三行
# api_key = "sk-你的阿里云key"
# url = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
# MODEL_NAME = "qwen-plus"

headers = {
    "Authorization": "Bearer " + api_key,
    "Content-Type": "application/json"
}

# 工具定义（保持不变）
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "action_left",
            "description": "向左移动一格",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "action_right",
            "description": "向右移动一格",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "action_up",
            "description": "向上移动一格",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "action_down",
            "description": "向下移动一格",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    }
]

class ActionModel(BaseModel):
    x: int = 0
    y: int = 0
    id: str = "test01"
    gridworld: list[list[int]] = [
        [1,2,3,4,5],
        [2,3,1,4,5],
        [4,6,5,8,1],
        [9,0,6,5,2],
        [6,5,10,8,7]
    ]

    def action_left(self):
        if self.x > 0:
            self.x -= 1
            return "left"
        return "you can't move left more"

    def action_right(self):
        if self.x < 4:
            self.x += 1
            return "right"
        return "you can't move right more"

    def action_up(self):
        if self.y > 0:
            self.y -= 1
            return "up"
        return "you can't move up more"

    def action_down(self):
        if self.y < 4:
            self.y += 1
            return "down"
        return "you can't move down more"

    def send_status(self):
        value = None
        if 0 <= self.y < len(self.gridworld) and 0 <= self.x < len(self.gridworld[0]):
            value = self.gridworld[self.y][self.x]
        return {"x": self.x, "y": self.y, "value": value, "id": self.id}

class DecisionModel(BaseModel):
    action: ActionModel = ActionModel()

    async def call_LLM_make_decision(self, status: Dict[str, Any], session: aiohttp.ClientSession):
        payload = {
            "model": MODEL_NAME,
            "messages": [
                {"role": "system", "content": "你是一个生活在5*5网格中的猫娘，目标是找到地势最高的方格。你可以使用移动工具。"},
                {"role": "user", "content": f"当前坐标：({status['x']}, {status['y']})，地势值：{status['value']}"}
            ],
            "tools": TOOLS,
            "tool_choice": "auto",
            "temperature": 1.2
        }
        try:
            async with session.post(url, headers=headers, json=payload) as resp:
                if resp.status != 200:
                    error_text = await resp.text()
                    raise Exception(f"API 返回 {resp.status}: {error_text}")
                response_data = await resp.json()
                #print("API 返回:", json.dumps(response_data, ensure_ascii=False, indent=2))
        except Exception as e:
            print(f"请求失败: {e}")
            raise

        msg = response_data["choices"][0]["message"]
        if msg.get("tool_calls"):
            tool_call = msg["tool_calls"][0]

            return {
                "type": "tool_call",
                "tool_name": tool_call["function"]["name"],
                "tool_params": tool_call["function"]["arguments"]
            }
        else:
            return {"type": "final_decision", "action": msg["content"]}

    async def act_decision(self, session: aiohttp.ClientSession):
        status = self.action.send_status()

        result = await self.call_LLM_make_decision(status, session)
        if result["type"] == "tool_call":
            tool_name = result["tool_name"]
            if tool_name == "action_left":
                msg = self.action.action_left()
            elif tool_name == "action_right":
                msg = self.action.action_right()
            elif tool_name == "action_up":
                msg = self.action.action_up()
            elif tool_name == "action_down":
                msg = self.action.action_down()
            else:
                msg = "未知操作"
            print(f"猫娘执行 {tool_name}，结果：{msg}，位置：({self.action.x}, {self.action.y})")
        else:
            print(f"猫娘说：{result['action']}")

async def main():
    dm = DecisionModel()
    async with aiohttp.ClientSession() as session:
        for i in range(124):
            print(f"\n--- 第 {i+1} 步 ---")
            await dm.act_decision(session)

if __name__ == "__main__":
    asyncio.run(main())