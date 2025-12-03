# Terraform Code Refactoring Tool

A Python tool that automatically refactors hardcoded Terraform code for Azure resources by:
- Extracting hardcoded values to `terraform.tfvars`
- Creating `variables.tf` with variable definitions
- Intelligently mapping resource IDs (direct references for internal resources, data sources for external resources)
- Generating refactored code in a new folder

## Installation

```bash
pip install -r requirements.txt
```

## Usage

```bash
python src/main.py --input ./hardcoded-terraform --output ./refactored-terraform
```

## Features

- **Value Extraction**: Automatically identifies and extracts hardcoded values from Terraform resources
- **Variable Generation**: Creates meaningful variable names and types based on context
- **Smart ID Mapping**: Uses direct resource references when resources exist in code, creates data sources for external resources
- **Dependency Analysis**: Builds dependency graphs and ensures proper resource ordering
- **Azure-Specific**: Optimized for Azure resource patterns and ID formats

## Output Structure

The refactored code will be generated in the output folder with:
- `variables.tf` - All variable definitions
- `terraform.tfvars` - All variable values
- `data.tf` - Data sources for external resources
- Refactored `.tf` files with variable references

