# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "wily-client @ git+https://github.com/wilyhq/wily-python",
# ]
# ///
"""Profiles: create with a proxy, find, change safely, clone, trash and restore."""

from wily_client import ConflictError, ProfileOs, WebrtcMode, Wily


def main() -> None:
    with Wily.connect() as wily:
        print('plan', wily.app.workspace().get('subscription'))
        print('profile defaults', wily.profiles.defaults())
        proxy = wily.proxies.find('de-residential-1')
        folder = wily.profiles.create_folder('Shops')
        folder = wily.profiles.rename_folder(folder.id, 'Shops demo')
        profile = wily.profiles.create(
            name='shop-de-1',
            local=True,  # New synthetic profile: no cloud snapshots to delete.
            folder_id=folder.id,
            os=ProfileOs.WINDOWS11,
            proxy_id=proxy.id,
            webrtc=WebrtcMode.PROXY,
            tags=['shop', 'de'],
            start_url='https://wily.bot/',
            launch_args=['--start-maximized'],
        )

        # `get` returns the profile with its ETag; passing it back to `update` refuses to overwrite
        # a change made meanwhile on another device.
        current = wily.profiles.get(profile.id)
        try:
            changed = wily.profiles.update(current, notes='warmed up', languages=['de-DE', 'en-US'])
            print('site languages', changed.languages)
        except ConflictError:
            print('changed elsewhere: read it again and retry')

        for p in wily.profiles.list(tag='shop'):
            print(p.name, p.state, p.proxy.name if p.proxy else '-')

        copy = wily.profiles.clone(profile.id)
        print('cookies', len(wily.profiles.cookies(copy.id)['cookies']))
        print('snapshots', len(wily.profiles.snapshots(copy.id)['snapshots']))
        # Destructive operations are explicit: clear_cookies, delete_cookies, restore_snapshot,
        # bulk('trash', [id]) and import_text(csv, dry_run=False).
        wily.profiles.delete(copy.id)  # to the trash
        wily.profiles.restore(copy.id)
        print('CSV preview', wily.profiles.import_text('name\nsynthetic', dry_run=True)['rows'])


if __name__ == '__main__':
    main()
