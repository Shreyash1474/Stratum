import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
engine = create_engine(os.environ["DATABASE_URL"], hide_parameters=True, pool_pre_ping=True, pool_size=3, max_overflow=2)
Session = sessionmaker(engine, expire_on_commit=False)
