"""
Direct RDS connection with connection pooling.
"""

import time
import logging
from typing import Dict, Any, Optional, List

import pymysql

from .config import DBConfig

logger = logging.getLogger(__name__)

class DirectRDSConnector:
    """Database connector with direct connection and connection pooling"""

    def __init__(self, db_config: DBConfig, max_pool_size: int = 5, 
                 connection_timeout: int = 3600, check_interval: int = 300):
        """
        Initialize the direct RDS connector.
        
        Args:
            db_config: Database configuration
            max_pool_size: Maximum number of connections in pool
            connection_timeout: Connection timeout in seconds
            check_interval: Pool cleanup interval in seconds
        """
        self.db_config = db_config
        self._connection_pool: List[pymysql.Connection] = []
        self._max_pool_size = max_pool_size
        self._connection_timeout = connection_timeout
        self._last_connection_check = time.time()
        self._check_interval = check_interval

    def _get_connection(self) -> Optional[pymysql.Connection]:
        """Get a connection from the pool or create a new one"""
        # First check if we need to clean up the pool
        current_time = time.time()
        if current_time - self._last_connection_check > self._check_interval:
            self._cleanup_pool()
            self._last_connection_check = current_time

        # Try to get a connection from the pool
        if self._connection_pool:
            connection = self._connection_pool.pop()
            try:
                # Test if connection is still alive
                connection.ping(reconnect=False)
                logger.info("Reusing existing database connection from pool")
                return connection
            except Exception as e:
                logger.warning("Connection from pool is stale, creating new one: %s", str(e))
                try:
                    connection.close()
                except Exception:
                    pass

        # Create a new connection directly to RDS
        try:
            connection = pymysql.connect(
                host=self.db_config.host,
                port=self.db_config.port,
                user=self.db_config.user,
                password=self.db_config.password,
                db=self.db_config.name,
                cursorclass=pymysql.cursors.DictCursor,
                connect_timeout=30,
                charset='utf8mb4',
                autocommit=True
            )
            # Add creation timestamp for connection age tracking
            connection.creation_time = time.time()  # type: ignore
            logger.info("Created new direct database connection to %s:%s", 
                       self.db_config.host, self.db_config.port)
            return connection
        except Exception as e:
            logger.error("Direct database connection failed: %s", str(e))
            return None

    def _return_connection(self, connection: pymysql.Connection) -> None:
        """Return a connection to the pool if it's still valid"""
        if connection is None:
            return

        try:
            # Check if connection is still usable
            connection.ping(reconnect=False)

            # Check if the connection is too old
            if hasattr(connection, 'creation_time') and \
               time.time() - connection.creation_time > self._connection_timeout:  # type: ignore
                logger.info("Connection too old, closing instead of returning to pool")
                connection.close()
                return

            # Check if pool is full
            if len(self._connection_pool) < self._max_pool_size:
                self._connection_pool.append(connection)
                logger.info("Returned connection to pool (pool size: %d)",
                            len(self._connection_pool))
            else:
                logger.info("Pool full, closing connection")
                connection.close()
        except Exception as e:
            logger.warning("Connection invalid, not returning to pool: %s", str(e))
            try:
                connection.close()
            except Exception:
                pass

    def _cleanup_pool(self) -> None:
        """Clean up stale connections in the pool"""
        logger.info("Cleaning up connection pool (current size: %d)", len(self._connection_pool))
        valid_connections = []

        for conn in self._connection_pool:
            try:
                # Check if connection is still alive
                conn.ping(reconnect=False)

                # Check if connection is too old
                if hasattr(conn, 'creation_time') and \
                   time.time() - conn.creation_time > self._connection_timeout:  # type: ignore
                    logger.info("Closing stale connection (age: %.2f hours)",
                               (time.time() - conn.creation_time) / 3600)  # type: ignore
                    conn.close()
                else:
                    valid_connections.append(conn)
            except Exception:
                try:
                    conn.close()
                except Exception:
                    pass

        self._connection_pool = valid_connections
        logger.info("Connection pool cleaned (new size: %d)", len(self._connection_pool))

    def execute_query(self, query: str) -> List[Dict[str, Any]]:
        """
        Execute a query and return results using connection pooling
        
        Args:
            query: SQL query to execute
            
        Returns:
            List of dictionaries representing query results
        """
        logger.info("Executing query using connection pool...")
        connection = None
        try:
            connection = self._get_connection()
            if not connection:
                logger.error("Could not get database connection")
                return []

            with connection.cursor() as cursor:
                cursor.execute(query)
                results = cursor.fetchall()
                logger.info("Query returned %d results", len(results))
                return results
        except Exception as e:
            logger.error("Error executing query: %s", str(e))
            # If there was a connection error, don't return it to the pool
            if connection:
                try:
                    connection.close()
                    connection = None
                except Exception:
                    pass
            return []
        finally:
            # Return the connection to the pool if it's still valid
            if connection:
                self._return_connection(connection)

    def execute_query_with_params(self, query: str, params: tuple) -> List[Dict[str, Any]]:
        """
        Execute a parameterized query and return results using connection pooling
        
        Args:
            query: SQL query with parameter placeholders
            params: Parameter values for the query
            
        Returns:
            List of dictionaries representing query results
        """
        logger.info("Executing parameterized query using connection pool...")
        connection = None
        try:
            connection = self._get_connection()
            if not connection:
                logger.error("Could not get database connection")
                return []

            with connection.cursor() as cursor:
                cursor.execute(query, params)
                results = cursor.fetchall()
                logger.info("Parameterized query returned %d results", len(results))
                return results
        except Exception as e:
            logger.error("Error executing parameterized query: %s", str(e))
            # If there was a connection error, don't return it to the pool
            if connection:
                try:
                    connection.close()
                    connection = None
                except Exception:
                    pass
            return []
        finally:
            # Return the connection to the pool if it's still valid
            if connection:
                self._return_connection(connection)

    def execute_non_query(self, query: str, params: Optional[tuple] = None) -> int:
        """
        Execute a non-query SQL statement (INSERT, UPDATE, DELETE)
        
        Args:
            query: SQL query to execute
            params: Optional parameter values for the query
            
        Returns:
            Number of affected rows
        """
        logger.info("Executing non-query using connection pool...")
        connection = None
        try:
            connection = self._get_connection()
            if not connection:
                logger.error("Could not get database connection")
                return 0

            with connection.cursor() as cursor:
                if params:
                    affected_rows = cursor.execute(query, params)
                else:
                    affected_rows = cursor.execute(query)
                
                logger.info("Non-query affected %d rows", affected_rows)
                return affected_rows
        except Exception as e:
            logger.error("Error executing non-query: %s", str(e))
            # If there was a connection error, don't return it to the pool
            if connection:
                try:
                    connection.close()
                    connection = None
                except Exception:
                    pass
            return 0
        finally:
            # Return the connection to the pool if it's still valid
            if connection:
                self._return_connection(connection)

    def get_pool_stats(self) -> Dict[str, Any]:
        """Get current connection pool statistics"""
        return {
            "pool_size": len(self._connection_pool),
            "max_pool_size": self._max_pool_size,
            "connection_timeout": self._connection_timeout,
            "check_interval": self._check_interval,
            "last_cleanup": self._last_connection_check
        }

    def close_all(self) -> None:
        """Close all database connections"""
        logger.info("Closing all database connections...")

        # Close all connections in the pool
        for conn in self._connection_pool:
            try:
                conn.close()
            except Exception as e:
                logger.warning("Error closing connection: %s", str(e))

        self._connection_pool = []
        logger.info("All connections closed")
