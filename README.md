# Forex Risk Manager
 
A desktop position-size calculator for forex traders, built with Python and Tkinter. It works out the **maximum safe lot size** for a trade so that the total loss, including **spread and commission**, stays within your chosen risk limit. The defaults follow the **Pepperstone Razor** cost structure.
 
No third-party packages are needed. It runs on the Python standard library only.
 
## Features
 
- Maximum safe lot size, rounded **down** to the 0.01 lot step
- Spread and commission are included in the risk, not added afterwards
- Account currencies: **USD, EUR, CZK**
- 15 major and cross pairs (EUR/USD, GBP/USD, USD/JPY, EUR/JPY and more)
- Real FX reference rates fetched automatically from [Frankfurter](https://frankfurter.dev); no entry price is needed
- Optional manual rate fields if the online lookup fails
- Shows pip value, risk at safe size, notional exposure, estimated margin and the spread + commission cost for the safe lot size
## Requirements
 
- Python 3.8 or newer
- Tkinter (included with most Python installations; on some Linux distributions install `python3-tk`)
- Internet connection for FX rates (not needed if you enter the rates manually)
## Usage
 
```bash
python forex_risk_manager_pepperstone_v2.py
```

1. Choose the currency pair and your account currency.
2. Enter your balance, risk per trade (%), stop loss (pips), spread (pips), commission and leverage.
3. Press **Calculate**. Results update automatically when you change the pair or account currency.
### Default broker preset
 
| Setting | Default |
|---|---|
| Commission | USD 6.00 per 1.00 lot, round trip (USD 0.06 per 0.01 lot) |
| Spread | 0.1 pip (EUR/USD) |
| Standard lot | 100,000 units |
| Lot step | 0.01 |
 
Spread varies by pair and session, so adjust the field to the pair you trade.
 
## How it works
 
```
pip_value      = 100,000 × pip_size × quote→account rate      (per 1.00 lot)
spread_cost    = spread (pips) × pip_value                    (per 1.00 lot)
commission     = commission (USD) × USD→account rate          (per 1.00 lot)
total_per_lot  = stop × pip_value + spread_cost + commission
risk_budget    = balance × risk % / 100
safe_lots      = floor(risk_budget / total_per_lot, 0.01)
 
notional       = 100,000 × safe_lots × base→account rate
margin         = notional / leverage
```
 
Pip size is 0.0001 for most pairs and 0.01 for JPY pairs.
 
Three separate rates are used:
 
- **Quote → account** for pip value
- **Base → account** for notional and margin
- **USD → account** for the commission
### Example
 
EUR/USD, USD account, balance 1,000, risk 1%, stop 20 pips, spread 0.1 pip, commission USD 6, leverage 1:30:
 
| Result | Value |
|---|---|
| Risk budget | 10.00 USD |
| Pip value per 1.00 lot | 10.00 USD |
| Maximum safe lot size | 0.04 lots |
| Risk at safe size | 8.28 USD (stop 8.00 + spread 0.04 + commission 0.24) |
| Notional (at 1 EUR = 1.089 USD) | 4,355.60 USD |
| Margin | 145.19 USD |
<img width="1917" height="1032" alt="image" src="https://github.com/user-attachments/assets/7ce54ec7-a5fe-4710-840a-b57bcc714b76" />

 
The risk at safe size is below the budget because the lot size must round down to the 0.01 step.
 
## Limitations
 
- Frankfurter provides **daily reference rates** (not live broker quotes), so pip value, notional and margin are estimates.
- Margin is a simple notional / leverage estimate. Real broker margin rules can differ.
- Spread is a fixed input and does not reflect live or variable spreads.
- Slippage, swaps and gaps are not modelled.
## Disclaimer
 
This tool is for educational and planning purposes only. It is not financial advice and is not affiliated with Pepperstone. Trading leveraged products carries a high risk of loss. Always verify figures against your broker's platform before placing a trade.
 
## License
 
MIT license.

