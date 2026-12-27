/*
 * Copyright (c) Microsoft Corporation.
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */
package com.microsoft.lst_bench.input;

import com.microsoft.lst_bench.input.config.ExperimentConfig;
import com.microsoft.lst_bench.input.config.ImmutableExperimentConfig;
import java.util.Map;
import org.junit.jupiter.api.Assertions;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.DisabledIfSystemProperty;

@DisabledIfSystemProperty(named = "lst-bench.test.db", matches = ".*")
public class ExperimentProfileValidatorTest {

  @Test
  public void acceptsDeltaFileCow() {
    ExperimentConfig cfg =
        base("delta_file_cow")
            .metadata(
                Map.of(
                    "table_format", "delta",
                    "mode", "cow",
                    "metastore", "file"))
            .parameterValues(Map.of("catalog", "delta", "table_format", "delta"))
            .build();
    Assertions.assertDoesNotThrow(() -> ExperimentProfileValidator.validate(cfg));
  }

  @Test
  public void rejectsDeltaOnPolaris() {
    ExperimentConfig cfg =
        base("delta_polaris")
            .metadata(
                Map.of(
                    "table_format", "delta",
                    "mode", "cow",
                    "metastore", "polaris"))
            .parameterValues(Map.of("catalog", "polaris", "table_format", "delta"))
            .build();
    IllegalArgumentException ex =
        Assertions.assertThrows(
            IllegalArgumentException.class, () -> ExperimentProfileValidator.validate(cfg));
    Assertions.assertTrue(ex.getMessage().contains("NOT SUPPORTED"));
  }

  @Test
  public void rejectsDeltaOnUnityCatalog() {
    ExperimentConfig cfg =
        base("delta_uc")
            .metadata(
                Map.of(
                    "table_format", "delta",
                    "mode", "mor",
                    "catalog_type", "unity_catalog"))
            .parameterValues(Map.of("catalog", "unity", "table_format", "delta"))
            .build();
    Assertions.assertThrows(
        IllegalArgumentException.class, () -> ExperimentProfileValidator.validate(cfg));
  }

  @Test
  public void acceptsIcebergPolarisCow() {
    ExperimentConfig cfg =
        base("iceberg_polaris")
            .metadata(
                Map.of(
                    "table_format", "iceberg",
                    "mode", "cow",
                    "metastore", "polaris"))
            .parameterValues(Map.of("catalog", "polaris", "table_format", "iceberg"))
            .build();
    Assertions.assertDoesNotThrow(() -> ExperimentProfileValidator.validate(cfg));
  }

  @Test
  public void rejectsBlockedMetadata() {
    ExperimentConfig cfg =
        base("blocked_exp")
            .metadata(
                Map.of(
                    "table_format", "iceberg",
                    "mode", "cow",
                    "metastore", "polaris",
                    "status", "BLOCKED"))
            .parameterValues(Map.of("catalog", "polaris", "table_format", "iceberg"))
            .build();
    IllegalArgumentException ex =
        Assertions.assertThrows(
            IllegalArgumentException.class, () -> ExperimentProfileValidator.validate(cfg));
    Assertions.assertTrue(ex.getMessage().contains("BLOCKED"));
  }

  @Test
  public void rejectsBadWriteMode() {
    ExperimentConfig cfg =
        base("bad_mode")
            .metadata(
                Map.of(
                    "table_format", "delta",
                    "mode", "hybrid",
                    "metastore", "file"))
            .parameterValues(Map.of("catalog", "delta", "table_format", "delta"))
            .build();
    Assertions.assertThrows(
        IllegalArgumentException.class, () -> ExperimentProfileValidator.validate(cfg));
  }

  @Test
  public void allowsLegacyConfigWithoutFormatMetadata() {
    ExperimentConfig cfg = base("legacy").parameterValues(Map.of("catalog", "delta")).build();
    Assertions.assertDoesNotThrow(() -> ExperimentProfileValidator.validate(cfg));
  }

  private static ImmutableExperimentConfig.Builder base(String id) {
    return ImmutableExperimentConfig.builder().version(1).id(id).repetitions(1);
  }
}
