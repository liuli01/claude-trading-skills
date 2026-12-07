# A股日常脚本速查

本目录是一次性本地工具（`data/` 下均为本地缓存，不入库）。日常按“盘前 → 盘中 → 收盘后”三段使用。

## 盘前（9:00–9:25）

```bash
python3 skills/ashare-market-gate/scripts/market_gate.py --output-dir reports/  # 更新总闸门（仓位上限）
python3 scripts/ashare/watch_positions.py                                      # 竞价快照 + 距买点
```

## 盘中（9:25–15:05）

```bash
python3 scripts/ashare/watch_positions.py --watchlist data/ashare/watchlist.json
```

只在规则从“未触发”变“已触发”时输出 `ALERT`，同一天去重、换日重置；非交易时段输出 `IDLE`。
可直接挂 Windows 计划任务重复执行（见下文）。

## 收盘后（15:05 之后，顺序不能乱）

```bash
python3 skills/ashare-market-gate/scripts/market_gate.py --output-dir reports/   # ① 闸门
python3 scripts/ashare/screen_momentum.py --refresh-snapshot --output-dir reports/  # ② 动量
python3 skills/ashare-vcp/scripts/screen_vcp.py --output-dir reports/            # ③ VCP
python3 skills/ashare-breakout-planner/scripts/plan_breakouts.py \
    --account 100000 --risk-pct 1.0 --max-position-pct 20 --output-dir reports/  # ④ 买点/止损/股数
```

闸门必须在收盘后跑，盘中跑会漏掉当天收盘涨跌与成交量（派发日判断会偏一天）。

## 监控名单 `data/ashare/watchlist.json`

换候选/持仓**不用改代码**，只改这个文件。格式：

```json
{
  "watchlist": [
    {
      "symbol": "sz002708",
      "name": "光洋股份(候选A)",
      "rules": [
        ["above", 30.97, "放量突破 pivot 30.97 → 买点触发", 1.5],
        ["below", 29.42, "跌破止损 → 清仓"]
      ]
    }
  ]
}
```

- `above`：价格上穿；第 4 项为可选最小量比（买点建议 ≥1.5，无量不追）
- `below`：价格跌破
- `below_pct`：涨跌幅低于阈值，用于指数熔断
- `rules: []`：只观察、不告警（例如已清仓标的）

模板见 `scripts/ashare/watchlist.example.json`。

## Windows 定时任务

```bat
scripts\ashare\register_tasks.bat
```

注册三个任务：

| 任务 | 时间 | 内容 |
|---|---|---|
| A-share Premarket | 周一至周五 09:20 | 更新闸门 + 竞价快照 |
| A-share Sentinel | 周一至周五 09:25–15:05 每 2 分钟 | 跑一次哨兵 |
| A-share Close Pipeline | 周一至周五 15:10 | 闸门 → 动量 → Stockbee → VCP → 突破计划 |

日志：`logs/ashare_premarket.log`、`logs/ashare_sentinel.log`、`logs/ashare_close.log`。
`run_close.bat` 里的 `ACCOUNT` / `RISK_PCT` 改成自己的账户参数。

卸载：

```bat
schtasks /Delete /TN "A-share Premarket" /F
schtasks /Delete /TN "A-share Sentinel" /F
schtasks /Delete /TN "A-share Close Pipeline" /F
```

## 选股过滤：延伸度与除权

- **延伸度（EXTENDED）**：10 日涨幅 >35%、20 日涨幅 >50%、距 MA20 >25% 或距 MA50 >50%，
  任一超限即标记 `EXT`（不设买点，等重新筑底）。动量与 VCP 报告都会显示 `距MA20%` /
  `20日涨幅%`，突破计划器自动跳过 `EXT`。
- **除权校正**：监控名单的触发价用"最新昨收 ÷ 缓存最后收盘"的比例换算到除权后口径。
  日线缓存每次增量更新前会多取 10 个自然日做重叠校验，检测到复权口径变化就整段重拉，
  避免旧口径与新口径混在一起。

## 限流与代理池

默认直连：东财日线为主、腾讯兜底，失败退避重试，结果落盘缓存。**只有出现限流**
（HTTP 403/429/503、超时、RemoteDisconnected）且配置了代理时，才会换代理重试一次。

配置代理（任选其一）：

```bash
# 代理列表文件：每行 ip:port 或 http://ip:port 或 socks5://ip:port
export ASHARE_PROXY_FILE=/path/to/proxies.txt

# 或返回纯文本代理列表的接口（常见代理服务商提供）
export ASHARE_PROXY_API="https://your-proxy-provider/api?format=text"
```

行为与参考实现 `finance-ontology-v2/core/proxy` 一致：

- 取响应最快、最久未用的可用代理；成功累计、失败计数
- 连续失败 3 次自动移出池
- 状态存 `data/ashare/proxy_state.json`（本地，不入库）
- akshare 走 `HTTP_PROXY/HTTPS_PROXY` 环境变量注入；urllib 用独立 opener 显式指定

维护代理池：

```bash
python3 scripts/ashare/proxy_pool.py --show                      # 查看池状态
python3 scripts/ashare/proxy_pool.py --refresh --crawl --verify  # 抓取→验证→入库
```

> `--crawl` 会抓取公开免费代理站（89ip、ip3366），存活率通常很低，且可能触及对方
> 使用条款；生产环境建议使用自己的代理服务商 API。

## 数据缓存注意事项

- 日线缓存 `data/ashare/bars/` 在 15:05 前**不会**写入当天的半根 K 线（`data_layer._drop_partial_today`），
  盘中跑筛选不会污染收盘链路。
- **东财熔断**：`auto` 模式下东财连续失败 5 次，本进程内后续直接走腾讯源；收盘批处理已固定
  `--bar-source tx`，避免被东财限流拖垮整条链路。
- 指数缓存 `data/ashare/index_bars/` 由闸门技能维护，`--refresh` 可强制刷新。
- 板块/个股数据源：腾讯快照为主，东财日线为主、腾讯兜底（`--bar-source auto|em|tx`）。
