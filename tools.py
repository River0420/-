import pandas as pd
import json
from typing import List, Dict, Any

# 定義您的 Excel 檔案名稱和關鍵欄位名稱
EXCEL_FILE = "price_data.xlsx"
PART_NUMBER_COL = "PN"
PRICE_COL = "RS"
LEAD_TIME_COL = "LT"
MOQ_COL = "MOQ"

# 初始化一個 DataFrame 來存放資料，避免重複讀取檔案
df_data = None

def load_data_if_needed() -> pd.DataFrame:
    """如果資料還沒載入，就從 Excel 檔案中載入一次。"""
    global df_data
    if df_data is None:
        try:
            # 使用 pandas 讀取 Excel 檔案
            df_data = pd.read_excel(EXCEL_FILE)
            # 將所有用於比對的欄位轉換為字串，並填補 NaN 值為空字串，確保搜尋不會出錯
            df_data[PART_NUMBER_COL] = df_data[PART_NUMBER_COL].astype(str).fillna('')
            print(f"DEBUG: 成功載入資料，共 {len(df_data)} 筆記錄。")
        except FileNotFoundError:
            print(f"ERROR: 找不到檔案 {EXCEL_FILE}。請確認它在相同的資料夾中。")
            return pd.DataFrame()
        except Exception as e:
            print(f"ERROR: 載入檔案時發生錯誤: {e}")
            return pd.DataFrame()
    return df_data

def query_part_data(search_term: str) -> str:
    """
    【AI Agent 隔離查詢工具】
    根據使用者提供的料號關鍵字，在本地價格表中進行模糊搜尋，
    並返回找到的料號、價格、交期和MOQ資訊。

    這個函式將會被 AI 大腦 (LLM) 呼叫。

    Args:
        search_term: 使用者輸入的料號關鍵字 (例如 "LM393" 或 "A4988")。

    Returns:
        一個 JSON 格式的字串，包含所有匹配到的零件資訊清單。
    """
    # 載入資料
    df = load_data_if_needed()
    if df.empty:
        return json.dumps({"status": "error", "message": "無法載入價格資料，請檢查檔案是否存在。"})

    # 將搜尋詞轉為小寫，方便進行不區分大小寫的模糊匹配
    search_term_lower = search_term.lower()

    # 模糊匹配邏輯：找到 Part_Number 欄位中包含 search_term 的所有記錄
    # .str.contains() 是 Pandas 進行字串模糊搜尋的常用方法
    matches = df[df[PART_NUMBER_COL].str.lower().str.contains(search_term_lower, na=False)]

    if matches.empty:
        return json.dumps({
            "status": "not_found", 
            "message": f"在本地價格表中，找不到包含關鍵字 '{search_term}' 的任何料號記錄。"
        })

    # 提取需要的欄位資訊，並轉換成 Python 的 List[Dict] 格式
    results_list: List[Dict[str, Any]] = []
    for index, row in matches.iterrows():
        results_list.append({
            "Part_Number": row[PART_NUMBER_COL],
            "Reference_Price": f"{row[PRICE_COL]}", # 使用您 Excel 中的 RS 欄位
            "Lead_Time": f"{row[LEAD_TIME_COL]}",   # 使用您 Excel 中的 LT 欄位
            "MOQ": f"{row[MOQ_COL]}",               # 使用您 Excel 中的 MOQ 欄位
        })

    # 將結果轉換為 JSON 字串返回給 AI 大腦
    return json.dumps({"status": "success", "results": results_list})


# --- 測試區塊 (可選) ---
# 您可以在 VS Code 中運行這個檔案來單獨測試查詢功能
if __name__ == '__main__':
    print("--- 本地查詢功能測試 ---")
    
    # 假設您的 Excel 中有 "a1" 和 "b3"
    test_query = input("請輸入測試關鍵字 (例如 a1 或 b): ")
    
    if test_query:
        print(f"\n正在查詢: {test_query}...")
        result_json = query_part_data(test_query)
        
        # 解析 JSON 輸出
        result_dict = json.loads(result_json)
        
        if result_dict.get("status") == "success":
            print("✅ 查詢成功，結果清單:")
            for item in result_dict['results']:
                print(f"  - 料號: {item['Part_Number']}, 價格: {item['Reference_Price']}, 交期: {item['Lead_Time']}, MOQ: {item['MOQ']}")
        else:
            print(f"❌ 查詢失敗: {result_dict.get('message', '未知錯誤')}")
    else:
        print("未輸入關鍵字，測試結束。")
        