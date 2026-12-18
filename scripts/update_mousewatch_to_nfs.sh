#!/bin/bash
# Update mouse_watch.py to use NFS path when available
# This script modifies the BASE path to use NFS mount

SCRIPT="$HOME/.hermes/scripts/mouse_watch.py"
NFS_PATH="/Volumes/nextcloud/mousewatch"
LOCAL_PATH="$HOME/.hermes/cache/scratch/mousewatch"

# Check if NFS path exists (mounted)
if [ -d "$NFS_PATH" ]; then
    echo "NFS mount detected at $NFS_PATH"
    echo "Updating mouse_watch.py to use NFS scratch..."
    
    # Backup original
    cp "$SCRIPT" "$SCRIPT.bak"
    
    # Update BASE path to use NFS
    sed -i.bak "s|BASE = os.path.expanduser('~/.hermes/cache/scratch/mousewatch')|BASE = '$NFS_PATH'  # NFS shared scratch|" "$SCRIPT"
    
    echo "Updated. Backup saved to $SCRIPT.bak"
    echo "Watcher will now use: $NFS_PATH"
else
    echo "NFS mount not found at $NFS_PATH"
    echo "Mount thunder's NFS first, or use local sync script"
    echo ""
    echo "For Mac mini without NFS mount:"
    echo "  - Keep using local scratch: $LOCAL_PATH"
    echo "  - Run sync script periodically: ~/.hermes/scripts/sync_mousewatch_to_nfs.sh"
fi