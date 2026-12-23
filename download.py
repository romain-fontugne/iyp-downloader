import argparse
import csv
import os

from neo4j import GraphDatabase, READ_ACCESS
import yaml

# Separator used to write list values (e.g. from collect()) in a single CSV cell
LIST_SEPARATOR = '|'


def format_value(value):
    """Join lists into a single string, leave other values untouched."""
    if isinstance(value, list):
        return LIST_SEPARATOR.join(str(item) for item in value)
    return value


def run_query_and_export_to_csv(uri: str, user: str | None, password: str | None,
                                query: str, csv_path: str) -> None:
    auth = (user, password or '') if user else None
    # Write to a temporary file first, so a failure never leaves a partial CSV
    tmp_path = f'{csv_path}.tmp'

    with GraphDatabase.driver(uri, auth=auth) as driver:
        with driver.session(default_access_mode=READ_ACCESS) as session:
            # Query IYP
            result = session.run(query)
            column_names = result.keys()

            # Stream records to the CSV
            count = 0
            try:
                with open(tmp_path, mode='w', newline='', encoding='utf-8') as file:
                    writer = csv.writer(file)
                    writer.writerow(column_names)
                    for record in result:
                        writer.writerow([format_value(value) for value in record.values()])
                        count += 1
                os.replace(tmp_path, csv_path)
            except BaseException:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
                raise

    if count == 0:
        print("Warning: no data returned by query.")
    print(f"{count} rows saved to {csv_path}")


if __name__ == '__main__':

    # CLI interface
    parser = argparse.ArgumentParser(
            description="Execute given IYP query and save results in a file.")
    parser.add_argument('configuration_file', help='YAML file providing all parameters.')
    args = parser.parse_args()

    # Open and read the configuration YAML file
    with open(args.configuration_file, 'r', encoding='utf-8') as file:
        config = yaml.safe_load(file)

    # Fetch all parameters. Credentials are optional and can also be given with
    # environment variables.
    uri = config['iyp']['server']
    username = config['iyp'].get('username') or os.environ.get('IYP_USERNAME')
    password = config['iyp'].get('password') or os.environ.get('IYP_PASSWORD')
    query = config['query']
    output = config['output_fname']

    # Execute the query and save results
    run_query_and_export_to_csv(uri, username, password, query, output)
