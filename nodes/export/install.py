import sys
import os
import argparse

import dtlpy as dl


def main(project_id: str):
    # publish from the node dir so only this folder (with its manifest) ships in the DPK
    os.chdir(os.path.dirname(os.path.abspath(__file__)))

    if dl.token_expired():
        dl.login()

    try:
        print(f"Getting project: {project_id}")
        project = dl.projects.get(project_id=project_id)
        print(f"Project found: {project.name}")

        print(f"\nPublishing DPK from: {os.getcwd()}")
        dpk = project.dpks.publish()
        print(f"DPK published: {dpk.display_name} v{dpk.version}")

        try:
            print("Checking if app already exists...")
            app = project.apps.get(app_name=dpk.display_name)
            app.dpk_version = dpk.version
            app.update()
            print(f"App updated successfully: {app.name}")
        except dl.exceptions.NotFound:
            print("Installing new app...")
            app = project.apps.install(dpk=dpk, app_name=dpk.display_name)
            print(f"App installed successfully: {app.name}")

    except dl.exceptions.NotFound:
        print(f"Error: Project with ID '{project_id}' not found")
        sys.exit(1)
    except Exception as e:
        print(f"Error: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Install the Elasticsearch integration app in a project')
    parser.add_argument('--project_id', required=False, help='Project ID where the app will be installed')
    args = parser.parse_args()
    project_id = args.project_id or input("Enter your Dataloop project ID: ").strip()
    if not project_id:
        print("Error: project ID is required")
        sys.exit(1)
    main(project_id)
