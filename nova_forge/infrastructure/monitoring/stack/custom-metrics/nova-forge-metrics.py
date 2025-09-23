#!/usr/bin/env python3
"""
Nova Forge Custom Metrics Collector
Collects business and technical metrics specific to Nova Forge trading platform
"""

import time
import logging
import json
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import requests
import psycopg2
import redis
from prometheus_client import start_http_server, Gauge, Counter, Histogram, Info
from dataclasses import dataclass

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@dataclass
class MetricsConfig:
    """Configuration for metrics collection"""
    postgres_host: str = os.getenv('POSTGRES_HOST', 'localhost')
    postgres_port: int = int(os.getenv('POSTGRES_PORT', '5432'))
    postgres_db: str = os.getenv('POSTGRES_DB', 'nova_forge')
    postgres_user: str = os.getenv('POSTGRES_USER', 'nova_forge')
    postgres_password: str = os.getenv('POSTGRES_PASSWORD', '')

    redis_host: str = os.getenv('REDIS_HOST', 'localhost')
    redis_port: int = int(os.getenv('REDIS_PORT', '6379'))
    redis_password: str = os.getenv('REDIS_PASSWORD', '')

    api_base_url: str = os.getenv('API_BASE_URL', 'http://localhost:8080')
    metrics_port: int = int(os.getenv('METRICS_PORT', '9200'))
    collection_interval: int = int(os.getenv('COLLECTION_INTERVAL', '30'))

class NovaForgeMetricsCollector:
    """Custom metrics collector for Nova Forge platform"""

    def __init__(self, config: MetricsConfig):
        self.config = config
        self.setup_metrics()
        self.setup_connections()

    def setup_metrics(self):
        """Initialize Prometheus metrics"""

        # Trading metrics
        self.active_agents = Gauge(
            'nova_forge_active_agents',
            'Number of active trading agents'
        )

        self.trades_total = Counter(
            'nova_forge_trades_total',
            'Total number of trades executed',
            ['agent_id', 'symbol', 'side', 'status']
        )

        self.successful_trades_total = Counter(
            'nova_forge_successful_trades_total',
            'Total number of successful trades',
            ['agent_id', 'symbol', 'side']
        )

        self.failed_trades_total = Counter(
            'nova_forge_failed_trades_total',
            'Total number of failed trades',
            ['agent_id', 'symbol', 'side', 'error_type']
        )

        self.portfolio_value = Gauge(
            'nova_forge_portfolio_value',
            'Current portfolio value',
            ['portfolio_id', 'user_id']
        )

        self.profit_loss_total = Gauge(
            'nova_forge_profit_loss_total',
            'Total profit/loss',
            ['portfolio_id', 'period']
        )

        self.trade_execution_time = Histogram(
            'nova_forge_trade_execution_seconds',
            'Time taken to execute trades',
            ['agent_id', 'symbol'],
            buckets=[0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
        )

        # Agent metrics
        self.agent_last_heartbeat = Gauge(
            'nova_forge_agent_last_heartbeat',
            'Timestamp of last agent heartbeat',
            ['agent_id', 'strategy']
        )

        self.agent_response_seconds = Histogram(
            'nova_forge_agent_response_seconds',
            'Agent response time',
            ['agent_id', 'operation'],
            buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0]
        )

        self.strategy_performance = Gauge(
            'nova_forge_strategy_performance',
            'Strategy performance metrics',
            ['strategy_name', 'metric_type']
        )

        # Market data metrics
        self.market_data_last_update = Gauge(
            'nova_forge_market_data_last_update',
            'Timestamp of last market data update',
            ['symbol', 'exchange']
        )

        self.market_data_latency = Histogram(
            'nova_forge_market_data_latency_seconds',
            'Market data latency',
            ['symbol', 'exchange', 'data_type'],
            buckets=[0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0]
        )

        # Risk management metrics
        self.risk_violations = Counter(
            'nova_forge_risk_violations_total',
            'Total risk violations',
            ['violation_type', 'severity', 'portfolio_id']
        )

        self.risk_exposure = Gauge(
            'nova_forge_risk_exposure',
            'Current risk exposure',
            ['risk_type', 'portfolio_id']
        )

        # Database metrics
        self.db_connections_active = Gauge(
            'nova_forge_db_connections_active',
            'Active database connections'
        )

        self.cache_hit_rate = Gauge(
            'nova_forge_cache_hit_rate',
            'Cache hit rate',
            ['cache_type']
        )

        # Business metrics
        self.user_signups_total = Counter(
            'nova_forge_user_signups_total',
            'Total user signups',
            ['signup_type']
        )

        self.user_visits_total = Counter(
            'nova_forge_user_visits_total',
            'Total user visits',
            ['page']
        )

        # System info
        self.build_info = Info(
            'nova_forge_build_info',
            'Nova Forge build information'
        )

        logger.info("Prometheus metrics initialized")

    def setup_connections(self):
        """Setup database and cache connections"""
        try:
            # PostgreSQL connection
            self.postgres_conn = psycopg2.connect(
                host=self.config.postgres_host,
                port=self.config.postgres_port,
                database=self.config.postgres_db,
                user=self.config.postgres_user,
                password=self.config.postgres_password
            )
            logger.info("PostgreSQL connection established")
        except Exception as e:
            logger.error(f"Failed to connect to PostgreSQL: {e}")
            self.postgres_conn = None

        try:
            # Redis connection
            self.redis_client = redis.Redis(
                host=self.config.redis_host,
                port=self.config.redis_port,
                password=self.config.redis_password,
                decode_responses=True
            )
            self.redis_client.ping()
            logger.info("Redis connection established")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            self.redis_client = None

    def collect_trading_metrics(self):
        """Collect trading-related metrics"""
        if not self.postgres_conn:
            return

        try:
            cursor = self.postgres_conn.cursor()

            # Active agents
            cursor.execute("""
                SELECT COUNT(*) FROM trading_agents
                WHERE status = 'active' AND last_heartbeat > NOW() - INTERVAL '5 minutes'
            """)
            active_agents_count = cursor.fetchone()[0]
            self.active_agents.set(active_agents_count)

            # Portfolio values
            cursor.execute("""
                SELECT portfolio_id, user_id, current_value
                FROM portfolios
                WHERE status = 'active'
            """)
            for row in cursor.fetchall():
                portfolio_id, user_id, value = row
                self.portfolio_value.labels(
                    portfolio_id=portfolio_id,
                    user_id=user_id
                ).set(float(value))

            # Recent trades (last 5 minutes)
            cursor.execute("""
                SELECT agent_id, symbol, side, status, COUNT(*),
                       AVG(EXTRACT(EPOCH FROM execution_time)) as avg_execution_time
                FROM trades
                WHERE created_at > NOW() - INTERVAL '5 minutes'
                GROUP BY agent_id, symbol, side, status
            """)
            for row in cursor.fetchall():
                agent_id, symbol, side, status, count, avg_time = row

                # Update trade counters
                if status == 'completed':
                    self.successful_trades_total.labels(
                        agent_id=agent_id,
                        symbol=symbol,
                        side=side
                    )._value._value += count
                elif status == 'failed':
                    self.failed_trades_total.labels(
                        agent_id=agent_id,
                        symbol=symbol,
                        side=side,
                        error_type='unknown'
                    )._value._value += count

                # Update execution time
                if avg_time:
                    self.trade_execution_time.labels(
                        agent_id=agent_id,
                        symbol=symbol
                    ).observe(float(avg_time))

            # Agent heartbeats
            cursor.execute("""
                SELECT agent_id, strategy, EXTRACT(EPOCH FROM last_heartbeat)
                FROM trading_agents
                WHERE status = 'active'
            """)
            for row in cursor.fetchall():
                agent_id, strategy, heartbeat_timestamp = row
                self.agent_last_heartbeat.labels(
                    agent_id=agent_id,
                    strategy=strategy
                ).set(float(heartbeat_timestamp))

            cursor.close()
            logger.debug("Trading metrics collected")

        except Exception as e:
            logger.error(f"Error collecting trading metrics: {e}")
            if self.postgres_conn:
                self.postgres_conn.rollback()

    def collect_market_data_metrics(self):
        """Collect market data metrics"""
        if not self.redis_client:
            return

        try:
            # Market data freshness
            symbols = self.redis_client.smembers('tracked_symbols')
            for symbol in symbols:
                last_update = self.redis_client.get(f'market_data:{symbol}:last_update')
                if last_update:
                    self.market_data_last_update.labels(
                        symbol=symbol,
                        exchange='binance'
                    ).set(float(last_update))

            logger.debug("Market data metrics collected")

        except Exception as e:
            logger.error(f"Error collecting market data metrics: {e}")

    def collect_system_metrics(self):
        """Collect system-level metrics"""
        try:
            # Database connections
            if self.postgres_conn:
                cursor = self.postgres_conn.cursor()
                cursor.execute("SELECT count(*) FROM pg_stat_activity WHERE state = 'active'")
                active_connections = cursor.fetchone()[0]
                self.db_connections_active.set(active_connections)
                cursor.close()

            # Cache metrics
            if self.redis_client:
                info = self.redis_client.info()
                hit_rate = info.get('keyspace_hits', 0) / max(
                    info.get('keyspace_hits', 0) + info.get('keyspace_misses', 0), 1
                ) * 100
                self.cache_hit_rate.labels(cache_type='redis').set(hit_rate)

            logger.debug("System metrics collected")

        except Exception as e:
            logger.error(f"Error collecting system metrics: {e}")

    def collect_business_metrics(self):
        """Collect business metrics"""
        try:
            # API call to get business metrics
            response = requests.get(
                f"{self.config.api_base_url}/api/metrics/business",
                timeout=5
            )
            if response.status_code == 200:
                data = response.json()

                # User signups
                for signup_type, count in data.get('signups', {}).items():
                    self.user_signups_total.labels(signup_type=signup_type)._value._value = count

                # User visits
                for page, count in data.get('visits', {}).items():
                    self.user_visits_total.labels(page=page)._value._value = count

            logger.debug("Business metrics collected")

        except Exception as e:
            logger.error(f"Error collecting business metrics: {e}")

    def update_build_info(self):
        """Update build information"""
        try:
            build_info = {
                'version': os.getenv('BUILD_VERSION', 'unknown'),
                'commit': os.getenv('BUILD_COMMIT', 'unknown'),
                'branch': os.getenv('BUILD_BRANCH', 'unknown'),
                'build_date': os.getenv('BUILD_DATE', 'unknown'),
                'environment': os.getenv('ENVIRONMENT', 'production')
            }
            self.build_info.info(build_info)
            logger.debug("Build info updated")

        except Exception as e:
            logger.error(f"Error updating build info: {e}")

    def collect_all_metrics(self):
        """Collect all metrics"""
        logger.info("Starting metrics collection cycle")

        self.collect_trading_metrics()
        self.collect_market_data_metrics()
        self.collect_system_metrics()
        self.collect_business_metrics()
        self.update_build_info()

        logger.info("Metrics collection cycle completed")

    def run(self):
        """Main collection loop"""
        logger.info(f"Starting Nova Forge metrics collector on port {self.config.metrics_port}")

        # Start Prometheus metrics server
        start_http_server(self.config.metrics_port)

        # Initial collection
        self.collect_all_metrics()

        # Collection loop
        while True:
            try:
                time.sleep(self.config.collection_interval)
                self.collect_all_metrics()

            except KeyboardInterrupt:
                logger.info("Shutting down metrics collector")
                break
            except Exception as e:
                logger.error(f"Error in collection loop: {e}")
                time.sleep(5)  # Brief pause before retrying

def main():
    """Main entry point"""
    config = MetricsConfig()
    collector = NovaForgeMetricsCollector(config)
    collector.run()

if __name__ == '__main__':
    main()