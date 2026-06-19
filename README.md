# Unreal Exporter Extension for Modly

An independent workflow extension for **Modly** that allows you to instantly export and import 3D models (GLB, GLTF, FBX, OBJ) directly into a running instance of **Unreal Editor** using the native Python Remote Execution protocol.

![Workflow Example](docs/workflow-example.png)

---

## Features

- **Instant Connection (Polling Optimization)**: Uses optimized socket polling (every 50ms) to discover and connect to Unreal Editor in milliseconds.
- **Smart Directory Organization**:
  - Automatically groups static meshes, textures, and materials in clean folders.
  - Option to create a dedicated subfolder named after the asset.
  - Option to sort materials into a `Materials/` subfolder and textures into a `Textures/` subfolder, or import them flat.
- **Unified Renaming**: Automatically propagates your custom `Asset Name` to the Static Mesh asset, materials, and textures, bypassing legacy Interchange importer limitations.
- **Collision Generation**: Natively generates simplified collision hulls (NDOP18) on the imported static meshes inside the editor.
- **Auto-Save**: Option to automatically save the imported assets immediately to disk.

---

## Configuration in Unreal Engine

To allow Modly to communicate with Unreal Engine, you must enable the remote python script execution feature in your Unreal Editor project:

1. In Unreal Editor, go to **Edit > Plugins** and search for **Python Editor Script Plugin**. Ensure it is enabled (restart editor if prompted).
2. Go to **Edit > Project Settings**, search for **Python Remote Execution** and check the **Enable Remote Execution** box.

![Unreal Engine Remote Execution Settings](docs/remote-execution-ue.png)

---

## Installation in Modly

To install this extension in Modly, simply use the "Install from GitHub" option in the Modly Extensions manager and paste the repository URL:
`https://github.com/XPOL555/modly-unreal-exporter`

For more detailed instructions, please refer to the [Modly Extension Installation Guide](https://github.com/lightningpixel/modly#how-to-install-an-extension).

---

## Workflow Node Parameters

When you wire the **Export to Unreal** node into your Modly canvas, you can configure the following properties:

| Parameter | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| **Project Name** | String | *Empty* | Filter the destination project if you have multiple editors open simultaneously. |
| **Destination Path** | String | `/Game/Models` | Root content path where assets will be imported in Unreal. |
| **Asset Name** | String | *Empty* | Name of the imported Static Mesh. If empty, the file name will be used. |
| **Create Subfolder** | Select (Yes/No) | `Yes` | Create a folder named after the asset under the destination path to keep assets isolated. |
| **Materials/Textures in Subfolders** | Select (Yes/No) | `Yes` | Sort materials into `Materials/` and textures into `Textures/` subfolders relative to the asset. |
| **Auto Generate Collision** | Select (Yes/No) | `Yes` | Generate simplified collision hulls (NDOP18) on the Static Mesh asset. |
| **Auto Save** | Select (Yes/No) | `Yes` | Save the imported asset package immediately. |

---

## Import Results

Once the workflow runs, the extension will perform the import seamlessly and clean up any temporary files. Your static meshes and materials will appear organized and ready in your Unreal Content Browser:

![Unreal Engine Content Browser Result](docs/ue_example.png)
