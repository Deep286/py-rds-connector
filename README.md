# RDS Connection Utils

Simple Python utilities for connecting to AWS RDS databases with support for both direct connections and SSH tunneling through bastion hosts.

## Features

- **Direct RDS Connection**: Connect directly to RDS instances
- **SSH Tunnel Connection**: Connect to RDS through EC2 bastion hosts  
- **Connection Pooling**: Efficient connection management and reuse
- **Simple Configuration**: Environment variables or direct configuration

## Installation

```bash
pip install -r requirements.txt
```

## Quick Start

### Direct Connection

```python
from rds_utils import DirectRDSConnector, DBConfig

# Configure database
db_config = DBConfig(
    host="your-rds-endpoint.amazonaws.com",
    port=3306,
    name="your_database",
    user="your_username",
    password="your_password"
)

# Connect and query
connector = DirectRDSConnector(db_config)
results = connector.execute_query("SELECT * FROM your_table LIMIT 10")
print(results)
connector.close_all()
```

### SSH Tunnel Connection

```python
from rds_utils import SSHRDSConnector, DBConfig, SSHConfig

# Configure SSH and database
ssh_config = SSHConfig.from_key_path(
    host="your-bastion-host.amazonaws.com",
    user="ec2-user", 
    private_key_path="/path/to/your/private/key.pem"
)

db_config = DBConfig(
    host="your-rds-endpoint.amazonaws.com",
    port=3306,
    name="your_database",
    user="your_username",
    password="your_password"
)

# Connect and query through SSH tunnel
connector = SSHRDSConnector(ssh_config, db_config)
results = connector.execute_query("SELECT * FROM your_table LIMIT 10")
print(results)
connector.close_all()
```

### Environment Variables

Set these environment variables to use `from_env()` methods:

```bash
# Database
DB_HOST=your-rds-endpoint.amazonaws.com  
DB_PORT=3306
DB_NAME=your_database
DB_USER=your_username
DB_PASSWORD=your_password

# SSH (for tunneled connections)
SSH_HOST=your-bastion-host.amazonaws.com
SSH_USER=ec2-user
SSH_PRIVATE_KEY_PATH=/path/to/key.pem
# OR
PRIVATE_KEY_ENCODED=base64_encoded_key_content
```

Then use:

```python
# Load from environment
db_config = DBConfig.from_env()
ssh_config = SSHConfig.from_env()  # for SSH connections

connector = DirectRDSConnector(db_config)
# or
connector = SSHRDSConnector(ssh_config, db_config)
```

## Available Methods

- `execute_query(query)` - Execute SELECT queries
- `execute_query_with_params(query, params)` - Execute parameterized queries  
- `execute_non_query(query, params)` - Execute INSERT/UPDATE/DELETE
- `get_pool_stats()` - Get connection pool statistics
- `close_all()` - Close all connections and cleanup

## Requirements

- Python 3.7+
- pymysql
- paramiko (for SSH connections)
- sshtunnel (for SSH connections)