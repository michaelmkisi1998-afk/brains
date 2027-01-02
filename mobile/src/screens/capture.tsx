import {
  RecordingPresets,
  requestRecordingPermissionsAsync,
  setAudioModeAsync,
  useAudioRecorder,
} from 'expo-audio';
import { CameraView, useCameraPermissions } from 'expo-camera';
import { File } from 'expo-file-system';
import * as Location from 'expo-location';
import { useEffect, useRef, useState } from 'react';
import { Image, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import type { Json } from '../../../web/lib/form-rules';
import type { PhoneWords } from '../words';
import { PlainButton, plain, Say } from './plain';

export type Problem = keyof PhoneWords['problems'];
export class CaptureFailed extends Error {
  constructor(readonly problem: Problem) {
    super(problem);
  }
}

const PLACE_WITHIN = 60_000;
/** One voice, small enough for more than two hours in one file. */
const VOICE = { ...RecordingPresets.HIGH_QUALITY, numberOfChannels: 1, bitRate: 48_000 };
const FILES = ['image/jpeg', 'image/png', 'image/webp', 'audio/*'];

/** Where the phone is now, without any connection. */
export async function takePlace(): Promise<Json> {
  const { granted } = await Location.requestForegroundPermissionsAsync();
  if (!granted) throw new CaptureFailed('permission');
  let timer: ReturnType<typeof setTimeout> | undefined;
  const late = new Promise<never>((_, fail) => {
    timer = setTimeout(() => fail(new CaptureFailed('place')), PLACE_WITHIN);
  });
  const look = Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Highest });
  try {
    const { coords } = await Promise.race([look, late]);
    const near = (n: number) => Number(n.toFixed(6)); // About ten centimetres.
    return {
      ...{ lat: near(coords.latitude), lon: near(coords.longitude) },
      within: Math.max(0, Math.round(coords.accuracy ?? 0)),
    };
  } catch {
    throw new CaptureFailed('place');
  } finally {
    clearTimeout(timer);
  }
}

/** A file that a person picks, read without making a copy of it. Nothing if they change their mind. */
export async function pickFile(): Promise<Uint8Array | undefined> {
  const { result } = await File.pickFileAsync({ mimeTypes: FILES });
  return result ? result.bytes() : undefined;
}

type Taking = {
  p: PhoneWords;
  /** Gets the address of the plain copy. The caller deletes it, also after `cancel` and `fail`. */
  done: (uri: string) => void;
  fail: (problem: Problem) => void;
  cancel: () => void;
};

/** Deletes a plain copy. If it is gone already, or cannot go now, the next start clears it. */
function forgetFile(uri: string | null | undefined) {
  try {
    if (uri) new File(uri).delete();
  } catch {
    // Nothing to do here.
  }
}

export function TakePhoto({ p, done, fail, cancel }: Taking) {
  const [permission, ask] = useCameraPermissions();
  const camera = useRef<CameraView>(null);
  const [taken, setTaken] = useState<string>();
  const [busy, setBusy] = useState(false);
  const edge = useSafeAreaInsets();
  const closed = useRef(false);
  /** The plain copy that this screen still has to delete. */
  const copy = useRef<string>(undefined);
  useEffect(() => {
    closed.current = false;
    return () => {
      closed.current = true;
      forgetFile(copy.current);
    };
  }, []);
  useEffect(() => {
    if (permission?.granted) return;
    if (permission && !permission.canAskAgain) fail('permission');
    else if (permission)
      ask().then(
        (now) => now.granted || fail('permission'),
        () => fail('permission'),
      );
  }, [permission, ask, fail]);
  const forget = () => {
    forgetFile(copy.current);
    copy.current = undefined;
    setTaken(undefined);
  };
  const take = async () => {
    setBusy(true);
    try {
      const photo = await camera.current?.takePictureAsync({ quality: 0.7, exif: false });
      if (closed.current) return forgetFile(photo?.uri);
      copy.current = photo?.uri;
      setTaken(photo?.uri);
    } catch {
      if (closed.current) return;
      fail('other');
    }
    setBusy(false);
  };
  const use = () => {
    if (!copy.current) return;
    done(copy.current);
    copy.current = undefined; // Whoever took it deletes it.
  };
  return (
    <View style={[plain.fill, { paddingTop: edge.top }]}>
      {taken ? (
        <Image
          accessibilityIgnoresInvertColors
          source={{ uri: taken }}
          resizeMode="contain"
          style={{ flex: 1 }}
        />
      ) : (
        permission?.granted && <CameraView ref={camera} style={{ flex: 1 }} />
      )}
      <View style={[plain.row, { padding: 16, paddingBottom: edge.bottom + 12 }]}>
        <PlainButton grow onPress={cancel}>
          {p.cancel}
        </PlainButton>
        {taken && (
          <PlainButton grow onPress={forget}>
            {p.again}
          </PlainButton>
        )}
        <PlainButton main grow disabled={busy || !permission?.granted} onPress={taken ? use : take}>
          {taken ? p.use : p.take}
        </PlainButton>
      </View>
    </View>
  );
}

export function TakeSound({ p, done, fail, cancel }: Taking) {
  const recorder = useAudioRecorder(VOICE);
  const [on, setOn] = useState(false);
  const edge = useSafeAreaInsets();
  const closed = useRef(false);
  useEffect(() => {
    closed.current = false;
    return () => {
      closed.current = true;
    };
  }, []);
  const act = async () => {
    try {
      if (!on) {
        if (!(await requestRecordingPermissionsAsync()).granted) return fail('permission');
        await setAudioModeAsync({ allowsRecording: true });
        await recorder.prepareToRecordAsync();
        recorder.record();
        return setOn(true);
      }
      const { uri } = recorder;
      await recorder.stop();
      if (closed.current) return forgetFile(uri);
      if (!recorder.uri) return fail('other');
      done(recorder.uri);
    } catch {
      if (!closed.current) fail('other');
    }
  };
  return (
    <View style={[plain.fill, { paddingTop: edge.top + 16, paddingHorizontal: 16 }]}>
      <View style={{ flex: 1 }} accessibilityLiveRegion="polite">
        {on && <Say strong>{p.recording}</Say>}
      </View>
      <View style={[plain.row, { paddingBottom: edge.bottom + 12 }]}>
        <PlainButton grow onPress={cancel}>
          {p.cancel}
        </PlainButton>
        <PlainButton main grow onPress={act}>
          {on ? p.stopSound : p.startSound}
        </PlainButton>
      </View>
    </View>
  );
}
