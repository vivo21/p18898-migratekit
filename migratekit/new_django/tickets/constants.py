"""合同常量：角色、状态、优先级与分页/批量中文消息。"""
STAFF = ("agent", "admin")
STATUSES = ("open", "pending", "resolved", "closed")
PRIORITIES = ("low", "normal", "high", "urgent")
PAGE_MSG = "page 必须为正整数"
SIZE_MSG = "page_size 必须在 1 到 100 之间"
BATCH_MSG = "ids 必须为 1 到 50 个逗号分隔的正整数"
