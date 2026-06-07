from __future__ import annotations

import argparse

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.stock import Stock
from app.models.user import User
from app.models.watchlist import WatchlistItem
from app.services.market_data_sync import sync_daily_bars_in_session
from app.services.stock_code import normalize_a_share_code


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync daily A-share market data into PostgreSQL.")
    parser.add_argument("codes", nargs="*", help="Stock codes, for example 600519 000001.SZ")
    parser.add_argument("--watchlist-user", help="Sync one user's watchlist by username or email")
    parser.add_argument("--days", type=int, default=430)
    parser.add_argument("--trade-date", help="Sync full-market daily data by YYYYMMDD with only 3 Tushare calls")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        if args.trade_date:
            from app.services.market_data_sync import sync_market_daily_in_session

            rows = sync_market_daily_in_session(db, args.trade_date)
            db.commit()
            print(f"Synced {rows} full-market rows for trade date {args.trade_date}.")
            return

        codes = [normalize_a_share_code(code) for code in args.codes]
        if args.watchlist_user:
            user = db.scalar(
                select(User).where((User.username == args.watchlist_user) | (User.email == args.watchlist_user))
            )
            if user is None:
                raise SystemExit(f"User not found: {args.watchlist_user}")
            watchlist_codes = db.scalars(
                select(Stock.ts_code)
                .join(WatchlistItem, WatchlistItem.stock_id == Stock.id)
                .where(WatchlistItem.user_id == user.id)
            ).all()
            codes.extend(watchlist_codes)

        unique_codes = sorted({code for code in codes if code})
        if not unique_codes:
            raise SystemExit("No stock codes provided.")

        rows = sync_daily_bars_in_session(db, unique_codes, days=args.days)
        db.commit()
        print(f"Synced {rows} rows for {len(unique_codes)} stocks.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
