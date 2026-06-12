# 示例运行脚本

# 快速体验：命令行运行
python workflow.py "写一个待办事项管理程序，支持添加、删除、标记完成"

# Web界面运行（推荐）
streamlit run app.py

# 测试单个Agent
python -c "
from agents.product_manager import ProductManagerAgent
pm = ProductManagerAgent()
prd = pm.generate_prd('写一个简单的计算器')
print(prd)
"