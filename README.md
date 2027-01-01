# OpenCore Safe Share

Share your OpenCore EFI folder without your serial numbers, board ID, network address, boot password and Wi-Fi passwords. Makes a clean copy and then searches it for every old value.

**Created and owned by Shoukhin.** Python 3.10 or later, standard library only. Part of the [Hackintosh Guide](https://github.com/Shoukhin777/hackintosh-guide).

People post their EFI folder to ask for help, and with it their serial number, board number, hardware UUID and network address. Others then use the same values, and Apple may block them for everyone. Some folders even hold a Wi-Fi password.

## Use it

See what is in there. This changes nothing and never prints a value:

    python tool.py EFI

Make a copy that you can share:

    $ python tool.py EFI -o EFI-to-share

    Made neutral:
      PlatformInfo > Generic > SystemSerialNumber
      PlatformInfo > Generic > MLB
      PlatformInfo > Generic > SystemUUID
      PlatformInfo > Generic > ROM
      itlwm.kext > Wi-Fi > ssid
      itlwm.kext > Wi-Fi > password
    Left out:
      opencore-2027-01-01-120000.txt

    Clean copy: EFI-to-share
    It was searched for every old value, and none is left. Your own folder was not changed.
    People who use it must add their own serial numbers.

## What it does

1. Copies the folder. Your own folder is only read.
2. Replaces the serial values with those of the OpenCore sample file, clears the boot password, and removes Wi-Fi names and passwords.
3. Leaves out OpenCore logs, crash reports, SysReport folders and Mac leftovers.
4. Searches every file of the copy for each old value, as text, as bytes and in the usual spellings. If one turns up, for example in a note of yours, the copy is deleted and you are told which file it was.

## Limits

It knows the places where OpenCore and itlwm keep private values. A name or address in your own comments or file names is not found. Look through the copy before you publish it.

Apple allows macOS only on its own computers. Read the [notes about the license](https://github.com/Shoukhin777/hackintosh-guide/blob/main/docs/01-before-you-start.md#is-it-allowed) first.

## Tests

    python -m unittest -v

The tests run on Linux and Windows with Python 3.10 and 3.13.

## License

MIT. Apple, Mac and macOS are trademarks of Apple Inc. This project has nothing to do with Apple.
