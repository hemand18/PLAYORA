"""Create Step 11 billing, wallet, referral and promotion tables and seed plans."""
import json
from datetime import datetime, timedelta, timezone
from app.database import Base, engine, SessionLocal
from app import models  # noqa: F401

Base.metadata.create_all(bind=engine)
db=SessionLocal()
try:
    plans=[
      ("rookie","Rookie","A stronger start for competitive players.",0,30,["Player profile and stats","Community and matchmaking","Standard scrim access"]),
      ("pro","PLAYORA Pro","More tools for players who compete every week.",19900,30,["Everything in Rookie","Premium profile badge","Advanced performance insights","Priority recruitment visibility","Exclusive monthly events"]),
      ("elite","PLAYORA Elite","The complete competitive experience.",49900,30,["Everything in Pro","Elite profile frame","Featured team recruitment","Premium tournament access","Priority support"]),
    ]
    for code,name,desc,price,duration,features in plans:
        row=db.query(models.SubscriptionPlan).filter_by(code=code).first()
        if not row:
            db.add(models.SubscriptionPlan(code=code,name=name,description=desc,price_paise=price,duration_days=duration,features_json=json.dumps(features),is_active=True,sort_order=len(db.query(models.SubscriptionPlan).all())))
    db.commit()
    print("Step 11 schema ready; subscription plans seeded.")
finally: db.close()
