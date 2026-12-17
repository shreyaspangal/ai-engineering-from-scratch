# Linux for AI: my cheat sheet

Practised on 2026-12-17 in an Ubuntu 24.04 Docker container (`linux-lab`) on my Mac.
Start one again with:

```bash
docker run -it --name linux-lab ubuntu:24.04 bash
```

## First things on a new box

```bash
whoami              # which user am I? (# prompt = root, $ = normal user)
uname -m            # CPU type: x86_64 on most GPU clouds, aarch64 on my Mac's Docker
df -h               # how full are the disks?
nvidia-smi          # GPUs, their memory, and which PIDs use them
sudo apt update     # refresh the package list before any install
```

## Moving around and files

```bash
pwd                         # where am I?
ls -la                      # list everything, including hidden .files
cd ~                        # home (/root for root, /home/<user> otherwise)
cd ..                       # up one level (.. = parent, . = this folder)
mkdir -p a/b/c              # make nested folders in one go
touch notes.txt             # make an empty file
cp -r src/ backup/          # copy a folder
mv old.txt new.txt          # rename or move
rm file.txt                 # delete: no trash bin, gone for good
```

## Permissions

`-rw-r--r--` = type, then owner / group / others. r=4, w=2, x=1.

| Number | Letters | Use for |
|---|---|---|
| 755 | `rwxr-xr-x` | scripts and programs |
| 644 | `rw-r--r--` | normal files, configs |
| 600 | `rw-------` | secrets: `.env`, `~/.ssh/id_ed25519` |

```bash
chmod +x run.sh                 # "Permission denied" when running a script (even root needs an x bit)
chmod 600 .env                  # secrets readable by me only (not 744: that lets everyone read them)
sudo chown -R ubuntu:ubuntu /data   # give a folder (and everything inside) to user:group
ls -ld /data                    # show the folder itself, not its contents
```

Error clues: `No such file or directory` = the path doesn't exist (checked before permissions).
`Permission denied` / error 13 = the path exists, but I'm not allowed.

## Users, sudo, packages

```bash
su - ubuntu                     # become another user (exit to go back)
sudo whoami                     # prints root: sudo is for ONE command only
sudo apt install -y htop tmux curl rsync
which htop                      # where a program lives (/usr/bin on Linux)
```

## Processes

```bash
sleep 600 &                     # run in the background
ps aux | grep python            # find a process; 2nd column is the PID
kill 2148                       # polite stop: lets it save and clean up
kill -9 2148                    # force stop: only if the polite one fails
htop                            # live view; F6 → PERCENT_MEM to sort by memory, q to quit
```

The extra `grep ...` line in `ps aux | grep` output is grep finding itself. Ignore it.

## Disk full?

```bash
sudo du -h --max-depth=1 / 2>/dev/null | sort -hr | head -10
```

Skip line 1 (the grand total), then rerun on the biggest folder and keep drilling down.
Usual suspects: old checkpoints, `~/.cache/huggingface`, `~/.cache/pip`.

```bash
pip cache purge
sudo apt clean
```

## Moving files

```bash
curl -sO https://example.com/file      # downloads into the CURRENT folder: cd first!
scp file.txt user@host:~/              # one quick file
rsync -av ./data/ user@host:/data/     # big or many files: resends only what changed
```

## Keeping things running

| Need | Tool |
|---|---|
| a long training run I start and check on later | `tmux new -s train`, detach with Ctrl+B then D, `tmux attach -t train` |
| a service that runs 24/7 and survives reboots | `sudo systemctl enable --now <service>` |

## Mac vs Linux gotchas I hit

| Mac | Linux |
|---|---|
| `Model.py` and `model.py` are the same file | two different files: match case in imports |
| `sed -i '' 's/a/b/' file` | `sed -i 's/a/b/' file` |
| zsh, `~/.zshrc`, my aliases | bash, `~/.bashrc`, none of my aliases |
| `brew install`, `/opt/homebrew/bin` | `sudo apt install`, `/usr/bin` |
| `open`, `pbcopy` | not available over SSH |
