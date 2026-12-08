SmallWorlds without internet
============================

This stick installs a SmallWorlds community on a Linux machine (a laptop will
do) that has no internet, or restores the community's data into it.

What the machine needs
----------------------
- Linux with systemd, on the architecture this stick was made for
  (smallworlds-offline/architecture: amd64 = x86-64, arm64 = ARM; a stick
  without that file is amd64). install-smallworlds refuses another. 16 GB of
  memory (every application
  together uses about 10 GB); 40 GB free disk for the software, plus twice
  the community's data (live, and in the Recovery Points beside it).
- python3 (3.11 or newer), git, curl, openssl, ip, and dnsmasq (so phones
  find the community, see 3.). Most installations have them; if one is
  missing, install it while the machine still has internet:
    Debian/Ubuntu: sudo apt install git curl openssl iproute2 python3 dnsmasq-base
    Fedora:        sudo dnf install git-core curl openssl iproute python3 dnsmasq
- A network address, even without internet (a LAN, a router). A laptop on
  its own can make one (install-smallworlds says how). The install is bound
  to the address it found (K3s and every device's hosts line use it), so give
  the machine a fixed one: a DHCP reservation in the router, or the dummy one.

A Mac: install in a Linux VM (UTM or VMware Fusion). Apple Silicon needs an
arm64 stick, an Intel Mac an amd64 one. Give the VM 16 GB of memory, bridged
networking (with NAT, phones cannot reach it) and a fixed address. Eject the
stick in Finder, then pass it through to the VM (UTM: the USB icon in the
toolbar) and mount it there (lsblk; sudo mount /dev/sdX1 /mnt). An SD card
goes through a USB card reader. Keep the Mac awake (caffeinate -s).

1. Install (the software stick)
-------------------------------
    sudo bash /run/media/$USER/<stick>/install-smallworlds

If the stick was made without --domain/--apps, add them:

    sudo bash .../install-smallworlds --domain example.org --apps nextcloud,immich,jitsi,euro-office

Use the community's own domain: passkeys are bound to it. It takes 20 to 40
minutes (23 in the drill), most of it loading the images. Running it again continues where it
stopped. At the end it shows the addresses and where the passwords are
(/var/lib/smallworlds-offline/credentials.txt, readable by root). This machine
gets the community's names in /etc/hosts and trusts its certificate authority;
browsers keep their own list, so import
/var/lib/smallworlds-offline/smallworlds-ca.crt there (Firefox: Settings →
Privacy & Security → Certificates → View Certificates → Authorities → Import),
and on every other device that uses the community.

On a laptop the Recovery Points go on the same disk as the data. They help
against mistakes, not against losing the disk: keep the data stick.

2. Restore the data (the data stick)
------------------------------------
    sudo bash /run/media/$USER/<data stick>/restore-smallworlds

age asks for the passphrase the export's secrets were encrypted with (or pass
--age-identity <file> if it was encrypted to a key). The restored applications
stop until their data is back. It takes a few minutes plus the copying,
roughly a minute per GB from a USB 3 stick (1.2 GB took 7 minutes in the
drill, all of it included). Members then sign in as before, with the
same passkeys.

3. Members' devices and invitations
------------------------------------
Every device that uses the community needs three things, before a member
opens an invitation:
- the same network as this machine (Wi-Fi or cable; no internet needed);
- the community's names: this machine answers for them itself (the service
  smallworlds-lan-dns). Give devices this machine's address as their DNS
  server: in the router (FRITZ!Box: Home Network → Network → Network
  Settings → IPv4 → Local DNS server), or on each device (Wi-Fi settings →
  DNS manual; Android: Private DNS off). A computer can take the hosts line
  the install printed instead (also in /var/lib/smallworlds-offline/hosts);
- the certificate authority /var/lib/smallworlds-offline/smallworlds-ca.crt,
  installed and trusted. iPhone/iPad: install the profile, then Settings →
  General → About → Certificate Trust Settings → switch it on. Android:
  Settings → Security → Encryption & credentials → Install a certificate →
  CA certificate.

To invite someone, open https://join.<domain>/desk on this machine (or any
device on the network) and sign in as "operator", with the password from
/var/lib/smallworlds-offline/credentials.txt. Create the invitation and show
its QR code or print its card. The member creates the passkey on their own
device. Members restored from the data stick need no invitation.

More: doc/local-deployment.md ("Without internet") in the repository on the
stick (smallworlds-offline/git/smallworlds.bundle), and docs/adr/0069.
