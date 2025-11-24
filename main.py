import os
import json
import time

# 🚨 匯入我們在 tools.py 中寫好的查詢函式 🚨
# 確保 tools.py 和 main.py 在同一資料夾
from tools import query_part_data 

# --- 核心函式庫匯入 ---
from google import genai
from google.genai import types
from google.genai.errors import APIError 
# ----------------------

# 🚨🚨🚨 您的 API KEY 設置位置 🚨🚨🚨
# 請將 "您的真實金鑰貼在這裡" 替換成您自己的 Gemini API 金鑰。
API_KEY = "AIzaSyDJtRzdGv2XReFhqYhFkTwrI8DGq5IVU2I"  # <-- 請務必替換成您的真實金鑰
# ------------------------------------

MODEL_NAME = "gemini-2.5-flash"
MAX_RETRIES = 5

def initialize_client():
    """初始化 Gemini Client，並檢查 API Key。"""
    # 這裡的字串是檢查標記，不需要改動
    if API_KEY == "您的真實金鑰貼在這裡" and os.getenv("GEMINI_API_KEY") is None:
        print("🚨 致命錯誤：未提供 API Key。請將您的金鑰貼在 main.py 第 19 行。")
        return None
        
    try:
        # 優先使用程式碼中設置的金鑰
        client = genai.Client(api_key=API_KEY if API_KEY != "您的真實金鑰貼在這裡" else None)
        print("✅ Gemini 客戶端已成功初始化。")
        return client
    except Exception as e:
        print(f"初始化 Gemini 客戶端失敗。請確認您的 API Key 正確無誤。錯誤: {e}")
        return None

def run_agent_conversation(client: genai.Client, user_prompt: str):
    """
    執行 Agent 對話流程，包含 Function Calling 邏輯。
    """
    
    # 這是給模型的系統提示 (System Prompt)，用於定義 Agent 的專業角色
    system_prompt = (
        "你是一位專業的業務和技術報價助理。你的職責是利用工具庫中的 'query_part_data' 函式，"
        "查詢客戶提出的零件關鍵字，並根據結果提供專業、清晰的報價資訊 (包含料號、價格、交期、MOQ)。"
        "如果客戶的問題是詢問報價或零件數據，你必須使用工具。"
        "請保持簡潔和專業的語氣。"
    )

    # 🚨 Tool/Function Schema 定義 🚨
    tool_schema = {
        "function_declarations": [
            {
                "name": "query_part_data",
                "description": "用於從本地價格表 (price_data.xlsx) 中模糊搜尋零件的參考價格、交期和最小訂購量 (MOQ)。",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "search_term": {
                            "type": "STRING",
                            "description": "客戶想要查詢的零件關鍵字或不完整的料號 (例如: 'LM393' 或 '5A220')."
                        }
                    },
                    "required": ["search_term"]
                }
            }
        ]
    }
    
    # --- 第 1 次呼叫: 傳送使用者問題給 AI ---
    # 🚀 關鍵修正：將 types.Part.from_text(user_prompt) 改為使用字典結構 {"text": user_prompt}
    #              這可以繞開底層的參數傳遞錯誤，讓程式更穩定。
    contents = [
        types.Content(
            role="user", 
            parts=[{"text": user_prompt}] # 使用字典結構來定義文字部分
        )
    ]
    
    print(f"\n[AI 大腦] 接收到客戶查詢：{user_prompt}")
    print("--------------------------------------------------")

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            tools=[tool_schema] # 將工具描述傳遞給 AI
        )
    )

    # --- 檢查 AI 是否決定調用函式 ---
    if response.function_calls:
        
        # --- 第 2 步: 執行本地函式 ---
        function_call = response.function_calls[0]
        func_name = function_call.name
        args = dict(function_call.args)
        
        print(f"[{MODEL_NAME} 決定] 呼叫本地工具：{func_name} (參數: {args})")

        if func_name == "query_part_data":
            # 執行本地 Python 函式，獲取結果 (JSON 格式)
            tool_output_json = query_part_data(**args)
            
            # 準備將工具結果傳回給 AI
            function_response_part = types.Part.from_function_response(
                name=func_name,
                response={"content": tool_output_json}
            )

            print(f"[本地引擎] 查詢完成，結果已轉為 JSON 準備回傳...")

            # --- 第 3 次呼叫: 傳回工具結果給 AI ---
            # 將工具結果加入內容歷史，讓 AI 看到
            contents.append(types.Content(role="model", parts=response.candidates[0].content.parts))
            contents.append(types.Content(role="tool", parts=[function_response_part]))

            final_response = client.models.generate_content(
                model=MODEL_NAME,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    tools=[tool_schema]
                )
            )
            print("\n" + "="*50)
            print(f"🤖 Agent 最終回覆:\n{final_response.text}")
            print("="*50)
            
        else:
            print(f"錯誤：嘗試呼叫未知的本地工具 {func_name}")

    else:
        # 如果 AI 認為不需要工具 (例如只是問候)，則直接回覆
        print("\n" + "="*50)
        print(f"🤖 Agent 最終回覆 (無需工具):\n{response.text}")
        print("="*50)
        

# 程式的起始點
if __name__ == "__main__":
    client_instance = initialize_client()
    
    if client_instance:
        print("\n--- BOM Agent 報價測試模式 ---")
        print("提示: 輸入包含 '查', '報價', '價格' 等關鍵字的問題。")
        
        while True:
            try:
                user_input = input("請輸入您的查詢 (或輸入 'exit' 結束): ")
                if user_input.lower() == 'exit':
                    break
                if not user_input.strip():
                    continue

                run_agent_conversation(client_instance, user_input)
                
            except KeyboardInterrupt:
                print("\n程式結束。")
                break
            except Exception as e:
                # 這次我們只印出錯誤，讓程式回到輸入提示，而不是直接退出
                print(f"運行時發生錯誤: {e}")