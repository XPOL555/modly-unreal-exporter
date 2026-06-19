"""
Processor for the Unreal Exporter Modly Extension.

Reads one JSON line from stdin, performs Unreal Engine Python Remote Execution,
and writes JSON lines to stdout.
"""
import json
import os
import sys
import time
from pathlib import Path

# Add the current directory to sys.path so we can import remote_execution
sys.path.append(str(Path(__file__).parent.resolve()))

try:
    import remote_execution as remote
except ImportError as err:
    print(json.dumps({"type": "error", "message": f"Failed to import remote_execution: {err}"}), flush=True)
    sys.exit(1)


def emit(obj: dict) -> None:
    print(json.dumps(obj), flush=True)


def progress(pct: int, label: str) -> None:
    emit({"type": "progress", "percent": pct, "label": label})


def log(msg: str) -> None:
    emit({"type": "log", "message": msg})


def done(file_path: str) -> None:
    emit({"type": "done", "result": {"filePath": file_path}})


def error(msg: str) -> None:
    emit({"type": "error", "message": msg})


def main() -> None:
    # 1. Parse Input
    try:
        raw = sys.stdin.readline()
        if not raw:
            error("No input received on stdin")
            return
        data = json.loads(raw)
    except Exception as e:
        error(f"Failed to parse stdin: {e}")
        return

    input_data = data.get("input", {})
    params = data.get("params", {})
    
    input_path = input_data.get("filePath")
    if not input_path or not Path(input_path).is_file():
        error(f"Input mesh file not found: {input_path}")
        return

    # Normalize parameters
    project_name = str(params.get("project_name", "")).strip()
    destination_path = str(params.get("destination_path", "/Game/Models")).strip()
    asset_name = str(params.get("asset_name", "")).strip()
    
    use_subfolder = str(params.get("use_subfolder", "true")).lower() == "true"
    organize_materials_textures = str(params.get("organize_materials_textures", "true")).lower() == "true"
    auto_generate_collision = str(params.get("auto_generate_collision", "true")).lower() == "true"
    import_materials_textures = str(params.get("import_materials_textures", "true")).lower() == "true"
    auto_save = str(params.get("auto_save", "true")).lower() == "true"

    # Extract file name without extension
    file_name = Path(input_path).stem
    chosen_name = asset_name if asset_name else file_name

    # Normalize paths for Unreal Engine (forward slashes)
    file_path_clean = str(Path(input_path).resolve()).replace('\\', '/')

    log(f"Configuring export for: {file_path_clean}")
    log(f"Target Unreal Path: {destination_path}")
    log(f"Asset Name: {chosen_name}")
    log(f"Create Subfolder: {use_subfolder}")
    log(f"Materials/Textures in Subfolders: {organize_materials_textures}")

    # 2. Start Remote Execution Client
    progress(10, "Searching for active Unreal Editor instances...")
    
    config = remote.RemoteExecutionConfig()
    # Use standard default settings (multicast TTL=0 local host only)
    remote_exec = remote.RemoteExecution(config)
    
    try:
        remote_exec.start()
        # Poll for active nodes (up to 1.5 seconds)
        for _ in range(30):
            time.sleep(0.05)
            if remote_exec.remote_nodes:
                break
    except Exception as e:
        error(f"Failed to start remote execution: {e}")
        remote_exec.stop()
        return

    nodes = remote_exec.remote_nodes
    if not nodes:
        error(
            "No running Unreal Editor instance found.\n"
            "Please ensure that:\n"
            "1. Unreal Editor is open and active.\n"
            "2. The 'Python Editor Script Plugin' is enabled in Edit > Plugins.\n"
            "3. 'Enable Remote Execution' is turned on in Project Settings > Plugins > Python."
        )
        remote_exec.stop()
        return

    # 3. Select Target Editor Node
    target_node = None
    if project_name:
        log(f"Filtering active Unreal editors for project: '{project_name}'...")
        for node in nodes:
            node_project = node.get("project_name", "")
            if node_project.lower() == project_name.lower():
                target_node = node
                break
        if not target_node:
            log(f"Warning: No open editor matches project name '{project_name}'. Available: {[n.get('project_name') for n in nodes]}")
            log("Falling back to the first available editor.")
            target_node = nodes[0]
    else:
        target_node = nodes[0]

    log(f"Connecting to Unreal Editor: Project='{target_node.get('project_name')}', Instance='{target_node.get('instance_id')}'")
    
    # 4. Connect and Run Import Command
    progress(50, "Sending import command to Unreal Engine...")
    
    try:
        remote_exec.open_command_connection(target_node["node_id"])
    except Exception as e:
        error(f"Failed to open connection to Unreal Editor: {e}")
        remote_exec.stop()
        return

    # Construct the Python block to execute in Unreal Engine
    ue_script = f"""import unreal

def run_import():
    source_file_name = "{file_name}"
    chosen_name = "{chosen_name}"
    base_dest = "{destination_path}"
    use_subfolder = {use_subfolder}
    organize_materials_textures = {organize_materials_textures}
    auto_save = {auto_save}
    auto_generate_collision = {auto_generate_collision}

    dest_path_clean = base_dest.rstrip('/')
    if not dest_path_clean.startswith('/'):
        dest_path_clean = '/' + dest_path_clean

    # Temporary import path named after the source file
    temp_import_path = f"{{dest_path_clean}}/{{source_file_name}}"
    
    if not unreal.EditorAssetLibrary.does_directory_exist(temp_import_path):
        unreal.EditorAssetLibrary.make_directory(temp_import_path)

    # Set up Asset Import Task
    task = unreal.AssetImportTask()
    task.filename = "{file_path_clean}"
    task.destination_path = temp_import_path
    task.replace_existing = True
    task.automated = True
    task.save = auto_save

    # Execute import tasks
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    asset_tools.import_asset_tasks([task])
    
    imported_paths = task.get_editor_property('imported_object_paths')
    if not imported_paths:
        raise RuntimeError("Unreal Engine failed to import: {file_path_clean}")

    print("Successfully imported assets to temp path: " + str(imported_paths))

    # Process and move each asset based on type and folder settings
    assets = unreal.EditorAssetLibrary.list_assets(temp_import_path, recursive=True)
    for asset_path in assets:
        parts = asset_path.split('.')
        package_path = parts[0]
        asset_name = parts[1] if len(parts) > 1 else package_path.split('/')[-1]
        
        # Load asset to inspect type
        asset = unreal.EditorAssetLibrary.load_asset(asset_path)
        if not asset:
            continue
            
        new_asset_name = asset_name
        if source_file_name in asset_name:
            new_asset_name = asset_name.replace(source_file_name, chosen_name)
            
        # Determine target folder path
        if isinstance(asset, unreal.StaticMesh):
            target_folder = f"{{dest_path_clean}}/{{chosen_name}}" if use_subfolder else dest_path_clean
        elif isinstance(asset, (unreal.MaterialInterface, unreal.Material)):
            if organize_materials_textures:
                target_folder = f"{{dest_path_clean}}/{{chosen_name}}/Materials" if use_subfolder else f"{{dest_path_clean}}/Materials"
            else:
                target_folder = f"{{dest_path_clean}}/{{chosen_name}}" if use_subfolder else dest_path_clean
        elif isinstance(asset, (unreal.Texture, unreal.Texture2D)):
            if organize_materials_textures:
                target_folder = f"{{dest_path_clean}}/{{chosen_name}}/Textures" if use_subfolder else f"{{dest_path_clean}}/Textures"
            else:
                target_folder = f"{{dest_path_clean}}/{{chosen_name}}" if use_subfolder else dest_path_clean
        else:
            target_folder = f"{{dest_path_clean}}/{{chosen_name}}" if use_subfolder else dest_path_clean

        # Ensure target folder exists
        if not unreal.EditorAssetLibrary.does_directory_exist(target_folder):
            unreal.EditorAssetLibrary.make_directory(target_folder)
            
        # Rename and move to target folder
        new_package_path = f"{{target_folder}}/{{new_asset_name}}"
        unreal.EditorAssetLibrary.rename_asset(asset_path, f"{{new_package_path}}.{{new_asset_name}}")

    # Finally, delete the temp import directory since it is empty now
    unreal.EditorAssetLibrary.delete_directory(temp_import_path)

    # Post-process all static meshes in the final folders (Collision generation and Saving)
    final_folder_path = f"{{dest_path_clean}}/{{chosen_name}}" if use_subfolder else dest_path_clean
    final_assets = unreal.EditorAssetLibrary.list_assets(final_folder_path, recursive=True)
    for asset_path in final_assets:
        asset = unreal.EditorAssetLibrary.load_asset(asset_path)
        if isinstance(asset, unreal.StaticMesh):
            if auto_generate_collision:
                try:
                    unreal.EditorStaticMeshLibrary.add_simple_collisions(asset, unreal.ScriptingCollisionShapeType.NDOP18)
                    print("Generated NDOP18 collision for: " + asset_path)
                except Exception as ce:
                    print("Could not generate collision: " + str(ce))
            if auto_save:
                unreal.EditorAssetLibrary.save_loaded_asset(asset)
        elif auto_save and asset:
            unreal.EditorAssetLibrary.save_loaded_asset(asset)

try:
    run_import()
except Exception as err:
    import traceback
    print("ERROR: " + str(err))
    print(traceback.format_exc())
    raise err
"""

    try:
        response = remote_exec.run_command(ue_script, exec_mode=remote.MODE_EXEC_FILE)
        
        # Output remote logs
        if "output" in response:
            for log_entry in response["output"]:
                msg = log_entry.get("message", "").strip()
                if msg:
                    log(f"[Unreal] {msg}")

        # Check result
        if not response.get("success"):
            error(f"Unreal import script failed: {response.get('result')}")
        else:
            progress(100, "Mesh successfully imported in Unreal Engine!")
            # Pass-through output
            done(input_path)
            
    except Exception as e:
        error(f"Remote command execution failed: {e}")
    finally:
        remote_exec.stop()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        import traceback
        error(f"{exc}\n{traceback.format_exc()}")
