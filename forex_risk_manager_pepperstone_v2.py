"""Forex Risk Manager — Pepperstone Razor preset (v3).
Changes vs. previous version:
  * Entry price removed. All conversions use real FX reference rates
    fetched from Frankfurter v2 (nothing is derived from an entry price).
  * Spread + commission cost is now shown for the MAXIMUM SAFE LOT SIZE
    (the size that already includes spread and commission in its risk).
Defaults from user-supplied broker figures: $6 per 1.00 lot round trip,
0.1 pip EUR/USD spread, standard lot 100,000 units, 0.01 lot step.
Account currencies: USD, EUR, CZK.
Only Python standard library + Tkinter required.
"""
import json, math, threading, urllib.request, tkinter as tk
from tkinter import ttk, messagebox

PAIRS = [
    "EUR/USD", "GBP/USD", "AUD/USD", "NZD/USD", "USD/JPY", "USD/CHF",
    "USD/CAD", "EUR/GBP", "EUR/JPY", "GBP/JPY", "EUR/CHF", "GBP/CHF",
    "AUD/JPY", "CAD/JPY", "CHF/JPY",
]
ACCOUNT_CURRENCIES = ["USD", "EUR", "CZK"]
CONTRACT_SIZE, LOT_STEP = 100_000, 0.01


class ForexRiskManager:
    def __init__(self, root):
        self.root = root
        root.title("Forex Risk Manager — Pepperstone Razor")
        root.geometry("830x750")
        root.minsize(760, 680)
        self.status = tk.StringVar(value="Ready")
        self.rate_date = tk.StringVar(value="FX rates: not loaded")
        self.values = {k: tk.StringVar(value="—") for k in (
            "budget", "pip", "lots", "risk", "notional", "margin",
            "commission", "costsafe", "conversion"
        )}
        self.pair = tk.StringVar(value="EUR/USD")
        self.account = tk.StringVar(value="USD")
        self.balance = tk.StringVar(value="10000")
        self.risk_pct = tk.StringVar(value="1")
        self.stop = tk.StringVar(value="20")
        self.spread = tk.StringVar(value="0.1")
        self.commission = tk.StringVar(value="6.00")
        self.leverage = tk.StringVar(value="30")
        self.manual_quote = tk.StringVar(value="")
        self.manual_base = tk.StringVar(value="")
        self.manual_usd = tk.StringVar(value="")
        self.request_id = 0
        self._build()
        self.pair.trace_add("write", self._pair_changed)
        self.account.trace_add("write", self._pair_changed)
        root.after(200, self.calculate)

    def _build(self):
        style = ttk.Style()
        try: style.theme_use("clam")
        except tk.TclError: pass
        style.configure("Title.TLabel", font=("Segoe UI", 17, "bold"))
        style.configure("Result.TLabel", font=("Segoe UI", 10, "bold"))
        outer = ttk.Frame(self.root, padding=15)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Forex Risk Manager", style="Title.TLabel").pack(anchor="w")
        ttk.Label(outer, text="Pepperstone Razor costs • position sizing with spread and commission").pack(anchor="w", pady=(2, 12))

        box = ttk.LabelFrame(outer, text="Trade settings", padding=9)
        box.pack(fill="x")
        for c in range(3): box.columnconfigure(c, weight=1)
        self._field(box, "Currency pair", ttk.Combobox, 0, 0, textvariable=self.pair, values=PAIRS, state="readonly")
        self._field(box, "Account currency", ttk.Combobox, 0, 1, textvariable=self.account, values=ACCOUNT_CURRENCIES, state="readonly")
        self._field(box, "Account balance", ttk.Entry, 0, 2, textvariable=self.balance)
        self._field(box, "Risk per trade (%)", ttk.Entry, 1, 0, textvariable=self.risk_pct)
        self._field(box, "Stop loss (pips)", ttk.Entry, 1, 1, textvariable=self.stop)
        self._field(box, "Spread (pips)", ttk.Entry, 1, 2, textvariable=self.spread)
        self._field(box, "Commission (USD per 1.00 lot, round trip)", ttk.Entry, 2, 0, textvariable=self.commission)
        self._field(box, "Leverage (30 = 1:30)", ttk.Entry, 2, 1, textvariable=self.leverage)
        ttk.Label(box, text="Preset from your table: $6.00 per 1.00 lot round trip ($0.06 per 0.01 lot) and 0.1 pip EUR/USD spread. Adjust spread for the pair/session you trade.", wraplength=760).grid(row=3, column=0, columnspan=3, sticky="w", padx=7, pady=(4, 2))

        fallback = ttk.LabelFrame(outer, text="Optional manual FX fallback", padding=9)
        fallback.pack(fill="x", pady=(10, 0))
        for c in range(3): fallback.columnconfigure(c, weight=1)
        ttk.Label(fallback, text="Quote currency → account currency").grid(row=0, column=0, sticky="w", padx=7)
        ttk.Entry(fallback, textvariable=self.manual_quote).grid(row=1, column=0, sticky="ew", padx=7, pady=4)
        ttk.Label(fallback, text="Base currency → account currency").grid(row=0, column=1, sticky="w", padx=7)
        ttk.Entry(fallback, textvariable=self.manual_base).grid(row=1, column=1, sticky="ew", padx=7, pady=4)
        ttk.Label(fallback, text="USD → account currency (commission)").grid(row=0, column=2, sticky="w", padx=7)
        ttk.Entry(fallback, textvariable=self.manual_usd).grid(row=1, column=2, sticky="ew", padx=7, pady=4)
        ttk.Label(fallback, text="Normally leave all blank: real FX rates are fetched automatically. Only enter a rate if the online lookup fails. Example: USD → EUR = 0.92 means USD 1 buys EUR 0.92.", wraplength=760).grid(row=2, column=0, columnspan=3, sticky="w", padx=7)

        controls = ttk.Frame(outer); controls.pack(fill="x", pady=9)
        ttk.Button(controls, text="Calculate", command=self.calculate).pack(side="left")
        ttk.Button(controls, text="Refresh FX rates", command=self.calculate).pack(side="left", padx=8)
        ttk.Label(controls, textvariable=self.status).pack(side="left", padx=8)
        ttk.Label(outer, textvariable=self.rate_date).pack(anchor="w", pady=(0, 6))

        results = ttk.LabelFrame(outer, text="Position sizing results", padding=9)
        results.pack(fill="both", expand=True)
        results.columnconfigure(0, weight=1); results.columnconfigure(1, weight=1)
        rows = [
            ("Risk budget", "budget"), ("Pip value per 1.00 lot", "pip"),
            ("Maximum safe lot size", "lots"), ("Estimated risk at safe size", "risk"),
            ("Notional exposure", "notional"), ("Estimated margin required", "margin"),
            ("Round-trip commission per 1.00 lot", "commission"),
            ("Spread + commission at maximum safe lot size", "costsafe"),
            ("FX conversion used", "conversion"),
        ]
        for i, (label, key) in enumerate(rows):
            r, c = divmod(i, 2)
            cell = ttk.Frame(results, padding=7); cell.grid(row=r, column=c, sticky="ew")
            ttk.Label(cell, text=label).pack(anchor="w")
            ttk.Label(cell, textvariable=self.values[key], style="Result.TLabel", wraplength=350).pack(anchor="w", pady=(3, 0))
        ttk.Label(outer, text="Standard lot = 100,000 base units; position size rounds DOWN to 0.01 lot. Margin is an estimate and broker rules can differ. Frankfurter rates are daily reference rates, not live trading quotes. Spread and commission are included in the risk, so the safe lot size already accounts for them.", wraplength=780).pack(anchor="w", pady=(9, 0))

    def _field(self, parent, label, widget_class, row, col, **kwargs):
        cell = ttk.Frame(parent, padding=7); cell.grid(row=row, column=col, sticky="ew")
        ttk.Label(cell, text=label).pack(anchor="w", pady=(0, 4))
        widget = widget_class(cell, **kwargs); widget.pack(fill="x")
        return widget

    def _pair_changed(self, *_):
        self.manual_quote.set(""); self.manual_base.set(""); self.manual_usd.set("")
        self.root.after(100, self.calculate)

    @staticmethod
    def _num(raw, label, zero=False):
        try: n = float(raw)
        except (ValueError, TypeError): raise ValueError(f"Enter a valid number for {label}.")
        if not math.isfinite(n) or n < 0 or (not zero and n == 0):
            raise ValueError(f"{label} must be {'zero or greater' if zero else 'greater than zero'}.")
        return n

    @classmethod
    def _optional_rate(cls, raw, label):
        return None if not raw.strip() else cls._num(raw, label)

    @staticmethod
    def _fetch_rate(base, quote):
        if base == quote: return 1.0, "same currency"
        url = f"https://api.frankfurter.dev/v2/rate/{base.lower()}/{quote.lower()}"
        req = urllib.request.Request(url, headers={"User-Agent": "ForexRiskManager/3.0"})
        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))
        rate = float(data["rate"])
        if not math.isfinite(rate) or rate <= 0: raise ValueError(f"Invalid rate for {base}/{quote}")
        return rate, data.get("date", "date unavailable")

    def calculate(self):
        try:
            base, quote = self.pair.get().split("/")
            account = self.account.get()
            balance = self._num(self.balance.get(), "account balance")
            risk_pct = self._num(self.risk_pct.get(), "risk percentage")
            if risk_pct > 100: raise ValueError("Risk percentage cannot exceed 100%.")
            stop = self._num(self.stop.get(), "stop loss")
            spread = self._num(self.spread.get(), "spread", zero=True)
            commission = self._num(self.commission.get(), "commission", zero=True)
            leverage = self._num(self.leverage.get(), "leverage")
            manual_q = self._optional_rate(self.manual_quote.get(), "manual quote-to-account rate")
            manual_b = self._optional_rate(self.manual_base.get(), "manual base-to-account rate")
            manual_usd = self._optional_rate(self.manual_usd.get(), "manual USD-to-account rate")
        except ValueError as exc:
            self.status.set("Check input values"); messagebox.showerror("Invalid input", str(exc)); return

        self.request_id += 1
        rid = self.request_id
        self.status.set("Retrieving required FX rates…")
        self.rate_date.set("FX rates: loading…")

        def worker():
            try:
                cache = {}

                def get(src, dst, manual):
                    """Real FX reference rate src -> dst (manual override if given)."""
                    if src == dst: return 1.0, "same currency"
                    if manual is not None: return manual, "manual rate"
                    if (src, dst) not in cache:
                        cache[(src, dst)] = self._fetch_rate(src, dst)
                    return cache[(src, dst)]

                qrate, qdate = get(quote, account, manual_q)      # pip value
                brate, bdate = get(base, account, manual_b)       # notional / margin
                urate, udate = get("USD", account, manual_usd)    # commission (USD)

                args = (qrate, brate, urate, qdate, bdate, udate, base, quote, account,
                        balance, risk_pct, stop, spread, commission, leverage)
                self.root.after(0, lambda: self._finish_if_current(rid, args))
            except Exception as exc:
                err = str(exc)
                self.root.after(0, lambda: self._error_if_current(rid, err))
        threading.Thread(target=worker, daemon=True).start()

    def _error_if_current(self, rid, error):
        if rid != self.request_id: return
        self.status.set("Automatic FX conversion failed")
        messagebox.showwarning("FX rate unavailable", "Could not retrieve a required conversion rate. Enter the missing rate(s) in Optional manual FX fallback and press Calculate again.\n\nDetails: " + error)

    def _finish_if_current(self, rid, args):
        if rid == self.request_id: self._calculate_results(*args)

    def _calculate_results(self, qrate, brate, urate, qdate, bdate, udate, base, quote, account,
                           balance, risk_pct, stop, spread, commission_usd, leverage):
        try:
            pip_size = 0.01 if quote == "JPY" else 0.0001
            pip_value = CONTRACT_SIZE * pip_size * qrate               # per 1.00 lot
            commission_account = commission_usd * urate                # per 1.00 lot, round trip
            spread_cost = spread * pip_value                           # per 1.00 lot
            total_per_lot = stop * pip_value + spread_cost + commission_account
            budget = balance * risk_pct / 100.0
            if total_per_lot <= 0: raise ValueError("Total risk per lot must be greater than zero.")
            raw_lots = budget / total_per_lot
            lots = max(0.0, math.floor((raw_lots + 1e-10) / LOT_STEP) * LOT_STEP)
            risk = lots * total_per_lot
            notional = CONTRACT_SIZE * lots * brate                    # real base→account rate
            margin = notional / leverage

            # Spread + commission for the maximum safe lot size
            spread_safe = spread_cost * lots
            commission_safe = commission_account * lots
            cost_safe = spread_safe + commission_safe

            self.values["budget"].set(f"{budget:,.2f} {account}")
            self.values["pip"].set(f"{pip_value:,.2f} {account}")
            self.values["lots"].set(f"{lots:.2f} lots")
            self.values["risk"].set(f"{risk:,.2f} {account}")
            self.values["notional"].set(f"{notional:,.2f} {account}")
            self.values["margin"].set(f"{margin:,.2f} {account}")
            self.values["commission"].set(f"{commission_account:,.2f} {account}")
            self.values["costsafe"].set(
                f"{cost_safe:,.2f} {account} (spread {spread_safe:,.2f} + commission {commission_safe:,.2f}, for {lots:.2f} lots)")

            parts = [f"1 {quote} = {qrate:.6g} {account} ({qdate})"]
            if base != quote: parts.append(f"1 {base} = {brate:.6g} {account} ({bdate})")
            if account != "USD": parts.append(f"1 USD = {urate:.6g} {account} ({udate})")
            self.values["conversion"].set("; ".join(dict.fromkeys(parts)))
            dates = list(dict.fromkeys([qdate, bdate, udate]))
            self.rate_date.set("Reference-rate dates: " + " / ".join(dates))
            self.status.set("Calculation updated")
        except (ValueError, ZeroDivisionError) as exc:
            self.status.set("Calculation error"); messagebox.showerror("Calculation error", str(exc))


if __name__ == "__main__":
    root = tk.Tk()
    app = ForexRiskManager(root)
    root.mainloop()
