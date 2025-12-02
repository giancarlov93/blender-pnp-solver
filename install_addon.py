import os
import sys
import shutil
import platform
import pathlib

def get_addon_name():
    """Derive the addon name from the current directory name."""
    return os.path.basename(os.getcwd())

def get_src_dir():
    """Get the absolute path to the 'src' directory."""
    return os.path.join(os.getcwd(), 'src')

def get_blender_base_path():
    """Get the base path for Blender configurations based on the OS."""
    system = platform.system()
    if system == 'Windows':
        return os.path.join(os.environ['APPDATA'], 'Blender Foundation', 'Blender')
    elif system == 'Darwin': # macOS
        return os.path.expanduser('~/Library/Application Support/Blender')
    else:
        # Fallback for Linux or other systems, though not explicitly requested, good to have.
        return os.path.expanduser('~/.config/blender')

def install_addon():
    addon_name = get_addon_name()
    src_dir = get_src_dir()
    blender_base = get_blender_base_path()

    if not os.path.exists(src_dir):
        print(f"Error: Source directory '{src_dir}' not found.")
        return

    if not os.path.exists(blender_base):
        print(f"Error: Blender configuration directory '{blender_base}' not found.")
        return

    print(f"Installing addon '{addon_name}' from '{src_dir}'...")
    print(f"Blender base directory: {blender_base}")

    # Iterate over all directories in the blender base path (versions)
    installed_count = 0
    for version in os.listdir(blender_base):
        version_path = os.path.join(blender_base, version)
        if not os.path.isdir(version_path):
            continue

        # Check if it looks like a version number (optional, but safer)
        # Blender versions are usually X.Y
        
        addons_path = os.path.join(version_path, 'scripts', 'addons')
        
        # Create addons folder if it doesn't exist (it should, but just in case)
        # Actually, if scripts/addons doesn't exist, maybe we shouldn't force it unless we are sure it's a valid blender ver.
        # But standard structure dictates it. Let's check if 'scripts' exists at least? 
        # The batch file blindly goes into %V\scripts\addons. Let's do the same but create if missing.
        
        destination = os.path.join(addons_path, addon_name)

        try:
            # Ensure the addons directory exists
            os.makedirs(addons_path, exist_ok=True)

            # Remove existing installation
            if os.path.exists(destination):
                if os.path.isdir(destination):
                    shutil.rmtree(destination)
                else:
                    os.remove(destination)
            
            # Copy new files
            shutil.copytree(src_dir, destination)
            print(f"  [OK] Installed to: {destination}")
            installed_count += 1
            
        except Exception as e:
            print(f"  [FAIL] Failed to install to {destination}: {e}")

    if installed_count == 0:
        print("Warning: No Blender installations found or no successful installations.")
    else:
        print(f"Successfully installed to {installed_count} Blender versions.")

if __name__ == "__main__":
    # Check for admin privileges if needed?
    # The original batch file forced admin. 
    # On Windows, writing to AppData usually doesn't require admin.
    # On macOS, writing to ~/Library doesn't require sudo.
    # We will try without elevation.
    
    try:
        install_addon()
    except KeyboardInterrupt:
        print("\nOperation cancelled.")
    except Exception as e:
        print(f"\nAn unexpected error occurred: {e}")
