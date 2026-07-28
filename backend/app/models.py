"""API schemas for the simulator service."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class SimRequest(BaseModel):
    strategy: str = Field("avellaneda_stoikov", description="naive | avellaneda_stoikov | rl_qlearning")
    horizon: int = Field(800, ge=50, le=5000)
    sigma: float = Field(0.7, ge=0.05, le=5.0, description="volatility, ticks/step")
    drift: float = Field(0.0, ge=-1.0, le=1.0, description="trend, ticks/step")
    seed: int = Field(7, ge=0, le=10_000_000)


class FrameOut(BaseModel):
    t: int
    fundamental: float
    mid: Optional[float]
    best_bid: Optional[int]
    best_ask: Optional[int]
    mm_bid: Optional[int]
    mm_ask: Optional[int]
    inventory: int
    cash: float
    pnl: float
    bids: list[list[int]]
    asks: list[list[int]]
    trades: int
    mm_fills: int


class SimResponse(BaseModel):
    strategy: str
    tick_size: float
    frames: list[FrameOut]
    pnl_curve: list[float]
    inventory_curve: list[int]
    metrics: dict
    params: dict


class BacktestRequest(BaseModel):
    strategies: list[str] = Field(default_factory=lambda: ["naive", "avellaneda_stoikov", "rl_qlearning"])
    episodes: int = Field(40, ge=1, le=200)
    horizon: int = Field(800, ge=50, le=5000)
    sigma: float = Field(0.7, ge=0.05, le=5.0)
    drift: float = Field(0.15, ge=-1.0, le=1.0)


class BacktestResponse(BaseModel):
    report: dict
    params: dict


class StrategyInfo(BaseModel):
    id: str
    name: str
    blurb: str
    trained: bool = False
