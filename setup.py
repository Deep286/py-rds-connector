from setuptools import setup, find_packages

# Read requirements from file
with open("requirements.txt", "r", encoding="utf-8") as f:
    requirements = [
        line.strip() 
        for line in f.readlines()
        if line.strip() and not line.startswith("#")
    ]

# Read long description from README
with open("README.md", "r", encoding="utf-8") as f:
    long_description = f.read()

setup(
    name="rds-connection-utils",
    version="1.0.0",
    description="Python utilities for connecting to AWS RDS databases with direct and SSH tunnel support",
    long_description=long_description,
    long_description_content_type="text/markdown",
    packages=find_packages(),
    python_requires=">=3.7",
    install_requires=requirements,
    keywords="aws rds mysql database connection ssh tunnel"
)
