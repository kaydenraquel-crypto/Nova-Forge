#!/usr/bin/env python3
"""Create test orchestration tables manually."""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from sqlalchemy import create_engine
from sqlmodel import SQLModel

# Import all models
from forge_orchestrator.persistence.models import *
from testing.models import *

def create_tables():
    """Create all tables."""
    # Use SQLite database file
    database_url = "sqlite:///nova_forge.db"
    engine = create_engine(database_url, echo=True)

    print("Creating all tables...")
    SQLModel.metadata.create_all(engine)
    print("Tables created successfully!")

if __name__ == "__main__":
    create_tables()