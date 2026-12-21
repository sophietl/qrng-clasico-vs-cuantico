import java.io.*;
import java.util.Random;

/** Genera salidas de java.util.Random (JDK real) para el harness.
 *  Uso: java JavaBits <semilla> <n> bits|ints <archivo_salida>
 *  bits: n bytes (0/1) con nextBoolean(); ints: n enteros nextInt(), uno por linea. */
public class JavaBits {
    public static void main(String[] a) throws Exception {
        long seed = Long.parseLong(a[0]);
        int n = Integer.parseInt(a[1]);
        String mode = a[2];
        Random r = new Random(seed);
        if (mode.equals("bits")) {
            byte[] b = new byte[n];
            for (int i = 0; i < n; i++) b[i] = (byte) (r.nextBoolean() ? 1 : 0);
            try (FileOutputStream f = new FileOutputStream(a[3])) { f.write(b); }
        } else {
            try (PrintWriter w = new PrintWriter(new FileWriter(a[3]))) {
                for (int i = 0; i < n; i++) w.println(r.nextInt());
            }
        }
    }
}
